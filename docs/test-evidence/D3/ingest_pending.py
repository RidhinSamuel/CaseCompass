"""Run the worker's `process_document` once for every pending document (no RabbitMQ in this run)."""
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.document import Document
from app.workers.ingest_worker import process_document

with SessionLocal() as db:
    ids = list(db.scalars(select(Document.id).where(Document.status == "pending")))
for i in ids:
    print(process_document(i))
