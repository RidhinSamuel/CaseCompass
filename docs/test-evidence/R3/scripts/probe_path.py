import sys, tempfile, pathlib
sys.path.insert(0, "tests/unit")
from test_d5_hygiene import user_path_hits, USER_PATH
cases = {
 "utf8": "x C:/Users/bob/a.exe".encode(),
 "utf8bom": b"\xef\xbb\xbf" + "x C:\\Users\\bob".encode(),
 "utf16bom": "x C:/Users/bob".encode("utf-16"),
 "utf16le_nobom": "x C:/Users/bob".encode("utf-16-le"),
 "utf16be_nobom": "x C:/Users/bob".encode("utf-16-be"),
 "latin1": "caf\xe9 C:/Users/bob".encode("latin-1"),
 "cp1252": "\u2014 \x93C:\\Users\\bob".encode("cp1252", "replace"),
 "userprofile": b"%USERPROFILE%\\x", "userprofile_lc": b"%userprofile%\\x",
 "docsettings": b"C:\\Documents and Settings\\bob\\x",
 "home_upper": b"/home/Bob/x", "home_dot": b"/home/bob.smith/x", "home_eol": b"see /home/bob",
 "home_app": b"/home/app/x (allowed)", "home_app2": b"/home/app2/x", "home_app_dash": b"/home/app-bob/x",
 "mac": b"/Users/bob/x", "api_users": b"/api/users/me", "root": b"/root/x", "tilde": b"~/x",
 "json_esc": b'"C:\\\\Users\\\\bob"', "unc": b"\\\\?\\C:\\Users\\bob", "urlenc": b"C%3A%5CUsers%5Cbob",
 "file_url": b"file:///C:/Users/bob/x", "forward_mixed": b"C:/users\\bob", "nul_in_text": b"abc\0def C:/Users/bob",
 "wsl": b"/mnt/c/Users/bob/x", "var": b"$HOME/x",
}
d = pathlib.Path(tempfile.mkdtemp())
for k, v in cases.items():
    (d / k).write_bytes(v)
    hit = bool(user_path_hits([k], d))
    print(f"{k:16} {'FLAGGED' if hit else 'not flagged'}")
