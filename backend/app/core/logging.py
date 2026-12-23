"""Logging setup (CC-104).

Stdlib logging to stdout, in one of two formats (`LOG_FORMAT`): `text` (default, one compact
line with the request id) or `json` (one object per line: ts, level, logger, message,
request_id, job_id when a worker job runs, exc). Every line goes through `SecretRedactingFilter`, which masks bearer tokens,
the value of an `Authorization:` header, `password=`/`token=`/`api_key=`-style values (quoted
or not, also in a Python dict repr), JSON secret fields, `?key=` query parameters, cookie
tokens (the app's own `cc_access` and `cc_refresh` included), `private_key=`, a
`Digest` Authorization value (also continued on indented lines), the whole value of a `Cookie:` or `Set-Cookie:` header (any cookie name), URL-encoded `name%3Dvalue` pairs, tuple reprs such as `('password', 'x')` and the password in connection URLs (also with an empty user). The request id comes from `app.core.observability`.
"""
import json
import logging
import re
import sys
from urllib.parse import urlsplit, urlunsplit

from app.core.observability import escape_control, job_id_var, request_id_var

_MASK = "***"
_SECRET_WORDS = (r"(?:password|passwd|secret|token|api[_-]?key|private[_-]?key|access_token|refresh_token"
                 r"|cc_access|cc_refresh|authorization)")
_PATTERNS = [
    # Authorization: Bearer xxx / Basic xxx
    (re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+"), rf"\1 {_MASK}"),
    # Authorization: Digest username="..", response=".." : everything to the end of the line
    (re.compile(r"(?i)(\bauthorization\s*:\s*digest\s+)[^\r\n]*(?:\r?\n[ \t]+[^\r\n]*)*"), rf"\1{_MASK}"),
    # Cookie: / Set-Cookie: any cookie name (a generic `session=`), the whole header value
    (re.compile(r"(?i)(\b(?:set-)?cookie\s*:\s*)[^\r\n]*"), rf"\1{_MASK}"),
    # URL-encoded pair: cc_refresh%3Dvalue
    (re.compile(rf"(?i)(\b[A-Za-z0-9_]*{_SECRET_WORDS}[A-Za-z0-9_]*%3d)[^\s&;,\"']+"), rf"\1{_MASK}"),
    # Authorization: <any scheme> xxx (Token, Digest, ...): the whole value is masked
    (re.compile(r"(?i)(\bauthorization\s*:\s*)(?:[A-Za-z]+\s+)?[^\s;,\"']+"), rf"\1{_MASK}"),
    # "password": "xxx"  (JSON)
    (re.compile(rf'(?i)("[A-Za-z0-9_]*{_SECRET_WORDS}[A-Za-z0-9_]*"\s*:\s*")[^"]*(")'), rf"\1{_MASK}\2"),
    # password="xxx", password='xxx', {'password': 'xxx'}: a quoted value, spaces included
    (re.compile(rf"""(?i)(\b[A-Za-z0-9_]*{_SECRET_WORDS}[A-Za-z0-9_]*["']?\s*[=:]\s*)(["']).*?\2"""),
     rf"\1\2{_MASK}\2"),
    # tuple / pair repr: ('password', 'xxx')
    (re.compile(rf"""(?i)(["'][A-Za-z0-9_]*{_SECRET_WORDS}[A-Za-z0-9_]*["']\s*,\s*)(["']).*?\2"""),
     rf"\1\2{_MASK}\2"),
    # ?key=xxx / &key=xxx (Gemini sends its API key as a query parameter)
    (re.compile(r"(?i)([?&]key=)[^\s&#\"']+"), rf"\1{_MASK}"),
    # password=xxx, GEMINI_API_KEY=xxx, access_token=xxx (stops at whitespace, ; & , quote)
    (re.compile(rf"(?i)(\b[A-Za-z0-9_]*{_SECRET_WORDS}[A-Za-z0-9_]*\s*[=:]\s*)[^\s;&,\"']+"), rf"\1{_MASK}"),
    # scheme://user:password@host, also with an empty user (redis://:password@host)
    (re.compile(r"(://[^/\s:@]*:)[^@/\s]+(@)"), rf"\1{_MASK}\2"),
]


def redact_secrets(text: str) -> str:
    """Mask credentials in free text so it is safe to log."""
    for pattern, repl in _PATTERNS:
        text = pattern.sub(repl, text)
    return text


class SecretRedactingFilter(logging.Filter):
    """Rewrites the message (arguments applied) with secrets masked; never drops a record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact_secrets(record.getMessage())
        record.args = None
        return True


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get() or "-"
        return True


class _JobIdFilter(logging.Filter):
    """` job=<document id>` in worker log lines written while a job runs, else empty."""

    def filter(self, record: logging.LogRecord) -> bool:
        job = job_id_var.get()
        record.job = f" job={job}" if job else ""
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Secrets in the traceback are masked as well."""

    def format(self, record: logging.LogRecord) -> str:
        data = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S") + f".{int(record.msecs):03d}Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None) or request_id_var.get() or "-",
        }
        job = job_id_var.get()
        if job:
            data["job_id"] = job
        if record.exc_info:
            data["exc"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(data, ensure_ascii=False)


class _TextFormatter(logging.Formatter):
    """One line per record: control characters in the message are escaped (log forging,
    T-A9-2); a traceback keeps its own lines. Secrets are masked in both."""

    def format(self, record: logging.LogRecord) -> str:
        record.msg = escape_control(record.getMessage())
        record.args = None
        return redact_secrets(super().format(record))


def setup_logging(level: str = "INFO", log_format: str = "text") -> None:
    """Configure the root logger. Idempotent: safe to call multiple times."""
    root = logging.getLogger()
    root.setLevel(level.upper())

    # Remove any pre-existing handlers to avoid duplicate log lines.
    for handler in list(root.handlers):
        root.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(_RequestIdFilter())
    handler.addFilter(_JobIdFilter())
    handler.addFilter(SecretRedactingFilter())
    if log_format.lower() == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            _TextFormatter(
                "%(asctime)s %(levelname)-8s %(name)s [%(request_id)s]%(job)s :: %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
    root.addHandler(handler)


def redact_url(url: str) -> str:
    """Hide the password in a connection URL so it is safe to log."""
    parts = urlsplit(url)
    if parts.password is None:
        return url
    netloc = parts.netloc.replace(f":{parts.password}@", ":***@", 1)
    return urlunsplit(parts._replace(netloc=netloc))


