import sys, tempfile, pathlib
sys.path.insert(0, "tests/unit")
from test_d5_hygiene import user_path_hits, USER_PATH
d = pathlib.Path(tempfile.mkdtemp())
cases = {
 "utf8.json": ('{"c":"C:/Users/bob/x.EXE"}'.encode(), True),
 "utf16.json": ('{"c":"C:/Users/bob/x.EXE"}'.encode("utf-16"), True),
 "latin1.txt": ('caf\xe9 C:/Users/bob/x'.encode("latin-1"), True),
 "unc.txt": (b'\\\\\\\\server\\\\home\\\\bob', False),
 "env.txt": (b'%USERPROFILE%\\.local\\bin\\graphify.EXE', True),
 "tilde.txt": (b'C:\\Documents and Settings\\bob\\x', True),
 "msys.txt": (b'/c/Users/bob/.local/bin/graphify', True),
 "wsl.txt": (b'/mnt/c/Users/bob/x', True),
 "esc.json": (b'{"c": "C:\\\\Users\\\\bob\\\\x"}', True),
 "d.txt": (b'D:/Users/bob', True),
 "root.txt": (b'/root/.local/bin/graphify', True),
}
for n,(b,exp) in cases.items():
    (d/n).write_bytes(b)
    hit = bool(user_path_hits([n], d))
    print(f"{n:12} flagged={hit} expected_flag={exp} {'OK' if hit==exp else 'MISS'}")
