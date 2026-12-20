"""B1 retest stand-in LLM (OpenAI-compatible chat endpoint): the answer quotes the start of
passage [1], so text from a deleted document is visible in a (cached) answer.
The reply delay in seconds is read from the file DELAY_FILE on every request (default 0), so a
test can make the LLM slow while a search is in flight.
Usage: python quote_llm.py PORT DELAY_FILE
"""
import json
import re
import sys
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DELAY_FILE = Path(sys.argv[2])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_a):
        pass

    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.end_headers()

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        user = next((m["content"] for m in body.get("messages", []) if m["role"] == "user"), "")
        m = re.search(r'<passage id="1">\n(.*?)\n</passage>', user, re.S)
        first = " ".join((m.group(1) if m else "no passage").split())[:220]
        try:
            delay = float(DELAY_FILE.read_text().strip() or 0)
        except (OSError, ValueError):
            delay = 0.0
        time.sleep(delay)
        text = f"From the documents [1]: {first}"
        data = json.dumps({
            "id": "quote", "object": "chat.completion", "created": 0, "model": "quote",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": text}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
