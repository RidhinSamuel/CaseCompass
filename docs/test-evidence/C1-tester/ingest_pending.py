"""Run the ingest worker function directly for every pending document (no RabbitMQ here).
Usage: DATABASE_URL=... python ingest_pending.py"""
import sys
sys.path.insert(0, "backend")
from sqlalchemy import text
from app.db.session import SessionLocal
from app.workers import ingest_worker as w

with SessionLocal() as db:
    ids = [r[0] for r in db.execute(text("SELECT id FROM documents WHERE status IN ('pending','processing')"))]
for i in ids:
    print(i, w.process_document(i))
