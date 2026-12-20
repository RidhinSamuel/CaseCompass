# Retest evidence: ticket A3d (defects T-A3-11, T-A3-12, T-A3-13)

Independent retest on 2026-12-20 of branch `ticket/A3d-proxy-and-pdf-fairness` (commit `e69548c`), on branch `retest/A3d`. Verdicts are in `docs/REQUIREMENTS.md` (defect table): T-A3-11, T-A3-12 and T-A3-13 verified; new open defect T-A3-14.

## Gate

- Every fix is in the code: `frontend/nginx.conf` replaces `X-Forwarded-For` with `$remote_addr`, `backend/Dockerfile` passes `--forwarded-allow-ips="$FORWARDED_ALLOW_IPS"` (default `127.0.0.1`), `docker-compose.yml` pins the frontend at `172.29.250.10` on `172.29.250.0/24` and trusts only it; `pdf_isolation.py` has the per-IP cap, the express lane and the least-recently-served order; `config.py` has `UVICORN_SUPERVISOR_MB = 44` and `PDF_EXTRACT_MEMORY_MB` default 200.
- The three former strict-xfail tests in `test_a3_retest2.py` lost their markers. Two were also edited, and both edits are fair. Test 11 sets `pdf_extract_express_seconds = 1.0`, which its docstring allows: the slow parse (3 s) is longer than the box, as the real hostile file (10.9 s) is longer than 8 s, and the assertion is unchanged. With the default 8 s the test fails, as it should. Test 12 now reads the trusted value and the nginx address from the Dockerfile and the compose file. This is needed: the old regex would read `\` from the new Dockerfile line, and the old fixed peer `172.18.0.5` is not the compose address. The test still fails if the image or compose trusts `'*'` while nginx appends.

## Automated runs (local, Python 3.11, Postgres 16 + pgvector)

ruff clean; smoke 4 passed; unit 416 passed + 1 strict xfail (the new T-A3-14 test), coverage 91%; security 43 passed; functional 87 passed + 4 xfailed (older open defects). CI run 50644048441 on `e69548c`: all 7 jobs succeeded.

## Files

| File | Shows |
|---|---|
| `results/fair_results.jsonl` | T-A3-11 attacks on real uvicorn (2 workers, defaults): victim results, attacker codes, live readers and zombies |
| `results/legit_results.jsonl` | 1 to 4 users uploading the dense 500-page text PDF at once |
| `results/hangup_results.json` | 40 hang-ups from 8 accounts on 8 IPs, then the same accounts and 4 new users |
| `results/dicts_results.jsonl` | Size of the per-process dictionaries after 1000 and 6000 distinct users/IPs; express turns per account |
| `results/nginx_test_local_shipped.txt` | `ci/nginx_test.sh` against an image with the shipped nginx config: passes |
| `results/nginx_test_local_old_append_config.txt` | The same with the old `$proxy_add_x_forwarded_for` line: 3 checks fail |
| `results/ci_run_50644048441_nginx_test.txt` | CI log lines: the nginx test ran against `case-compass-frontend:ci` built in the same job; the upstream got one address |
| `scripts/` | The harnesses used (client source addresses `127.0.x.y`; `PDF_DIR` points at the output of `genpdf.py`) and `shipped-nginx-test-image.Dockerfile` (the runtime stage without `apk upgrade` and the node build, which need package network) |

## Setup

- API: `uvicorn app.main:app --workers 2 --proxy-headers --forwarded-allow-ips="$FORWARDED_ALLOW_IPS"` (the Dockerfile CMD), Python 3.11, uvicorn 0.52, defaults for every PDF setting (30 s box, 200 MB, 2 slots, 1 per user, 1 per IP, 1 express slot, 8 s), Postgres 16 + pgvector, local RabbitMQ.
- Proxy: nginx 1.24 with the shipped `server` block. Only the listen port, root, include paths and upstream address were changed, and `proxy_bind 127.0.0.10` stands in for the fixed compose address (`FORWARDED_ALLOW_IPS=127.0.0.10`). In Docker: `nginx:1.27-alpine` with the shipped `nginx.conf` at `172.29.250.10` on a `172.29.250.0/24` network, with a uvicorn stand-in (`scripts/echo_asgi.py`) trusting only that address.
- PDFs (`scripts/genpdf.py`, plus the 610,929-byte hostile file from the earlier rounds): the reading times are in `docs/REQUIREMENTS.md`, row T-A3-13.

## Not tested

- The real backend image and a real 2 GB container: the `ghcr.io` uv base image cannot be pulled here. The real frontend image could not be built either (`apk upgrade` and `npm ci` need package network inside the build), so the shipped config was tested in `nginx:1.27-alpine` itself.
- The full compose stack with the real backend behind the real nginx. No CI test checks the client IP that the real backend resolves there.
- IPv6 clients (the limiter keys on the full address; a /64 gives an attacker unlimited addresses).
- The least-recently-served order on a live server (covered only by the unit test).
- A browser walkthrough of the new `429` "from your network" message.
