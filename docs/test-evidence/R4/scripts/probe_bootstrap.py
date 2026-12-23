"""R4: T-R3-5 retest with a stub `docker` (no Let's Encrypt). python probe_bootstrap.py REPO_ROOT
Cases: SIGINT / SIGTERM to the process group, SIGTERM to the script only, SIGHUP (closed terminal), and the
interaction of a late signal with a certbot that succeeds (stub writes live/<DOMAIN>/fullchain.pem after 6 s)."""
import os, signal, subprocess, sys, tempfile, time, pathlib
ROOT = pathlib.Path(sys.argv[1])
def run(label, sig, group, certbot_ok_after=None, signal_at=2.0, interrupt=True):
    tmp = pathlib.Path(tempfile.mkdtemp()); bin_dir = tmp / "bin"; bin_dir.mkdir(); certs = tmp / "certs"
    ok = ""
    if certbot_ok_after:
        ok = f'mkdir -p "{certs}/live/example.org"; echo REAL > "{certs}/live/example.org/fullchain.pem"; echo REALKEY > "{certs}/live/example.org/privkey.pem"; '
    stub = bin_dir / "docker"
    stub.write_text('#!/bin/sh\ncase "$*" in *certbot*) sleep %s; %s;; esac\nexit 0\n' % (certbot_ok_after or 30, ok))
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "DOMAIN": "example.org", "ACME_EMAIL": "a@example.org", "CERTS_DIR": str(certs), "ENV_FILE": "/dev/null"}
    p = subprocess.Popen(["bash", str(ROOT / "scripts/tls_bootstrap.sh")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(100):
        if (certs / "placeholder-example.org").exists(): break
        time.sleep(0.1)
    time.sleep(signal_at)
    (os.killpg if group else os.kill)(p.pid, sig)
    try: rc = p.wait(timeout=40)
    except subprocess.TimeoutExpired: rc = "still running"; os.killpg(p.pid, signal.SIGKILL)
    time.sleep(0.5)
    live = certs / "live" / "example.org"
    content = (live / "fullchain.pem").read_text()[:30].replace("\n", " ") if (live / "fullchain.pem").exists() else None
    os.system(f'pkill -f "sleep {certbot_ok_after or 30}" 2>/dev/null' if False else "true")
    print(f"{label:52} rc={rc!s:>5}  live/fullchain.pem: {'MISSING' if content is None else ('REAL cert kept' if content.startswith('REAL') else 'placeholder')}  placeholder-dir left: {(certs / 'placeholder-example.org').exists()}")
run("SIGINT to the process group (Ctrl-C)", signal.SIGINT, True)
run("SIGTERM to the process group", signal.SIGTERM, True)
run("SIGTERM to the script pid only (kill PID)", signal.SIGTERM, False)
run("SIGHUP to the process group (closed terminal)", signal.SIGHUP, True)
run("SIGHUP to the script pid only", signal.SIGHUP, False)
run("SIGTERM to script only, certbot succeeds at 6 s", signal.SIGTERM, False, certbot_ok_after=6)
