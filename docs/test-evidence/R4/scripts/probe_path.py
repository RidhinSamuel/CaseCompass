"""R4: T-R3-1 / T-R3-7(b) retest. Run from backend/: python ../docs/test-evidence/R4/scripts/probe_path.py"""
import sys, tempfile, pathlib
sys.path.insert(0, "tests/unit")
from test_d5_hygiene import user_path_hits
cjk = "日本語のテキスト" * 30
cases = {
 "utf8": "x C:/Users/bob/a.exe".encode(),
 "utf16le_nobom": "x C:/Users/bob".encode("utf-16-le"),
 "utf16be_nobom": "x C:/Users/bob".encode("utf-16-be"),
 "utf16le_nobom_crlf": "line1\r\nx C:\\Users\\bob\r\n".encode("utf-16-le"),
 "utf16le_cjk_then_path": (cjk + " C:/Users/bob").encode("utf-16-le"),
 "utf16be_cjk_then_path": (cjk + " C:/Users/bob").encode("utf-16-be"),
 "utf32le": "x C:/Users/bob".encode("utf-32-le"),
 "utf32be": "x C:/Users/bob".encode("utf-32-be"),
 "stray_nul": b"abc\0def C:/Users/bob",
 "stray_nul_in_path": b"abc C:/Us\0ers/bob",
 "many_nul_prefix": b"\0" * 50 + b" C:/Users/bob",
 "latin1": "caf\xe9 C:/Users/bob".encode("latin-1"),
 "urlenc": b"C%3A%5CUsers%5Cbob", "urlenc2f": b"C%3A%2FUsers%2Fbob",
 "text_starting_with_pdf_magic": b"%PDF-1.4\nC:/Users/bob",
 "home_app_dash": b"/home/app-bob/x", "home_app_dot": b"/home/app.smith/x", "home_app_ok": b"/home/app/x",
 "home_app2": b"/home/app2/x", "home_app_underscore": b"/home/app_x/y",
}
d = pathlib.Path(tempfile.mkdtemp())
for k, v in cases.items():
    (d / k).write_bytes(v)
    print(f"{k:28} {'FLAGGED' if user_path_hits([k], d) else 'not flagged'}")
