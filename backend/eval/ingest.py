"""Load the evaluation corpus into a separate database, synchronously, with the
app's real chunker and embedder (no RabbitMQ). Re-running replaces the corpus.

    EVAL_DATABASE_URL=... python -m eval.ingest [--docs cap_03,cap_04]
"""
from __future__ import annotations

import argparse
import os
import sys

from eval.common import DATASET, EVAL_USER_EMAIL, EVAL_USER_ID, database_url, load_corpus

os.environ["DATABASE_URL"] = database_url()

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.models.chunk import DocumentChunk  # noqa: E402
from app.models.document import Document  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.chunker import chunk_text  # noqa: E402
from app.services.embeddings import embed_texts  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", default=None, help="comma-separated doc ids (default: all)")
    docs = ap.parse_args(argv).docs
    only = docs.split(",") if docs else None
    engine = create_engine(database_url())
    with Session(engine) as db:
        db.execute(text("DELETE FROM documents WHERE user_id = :u"), {"u": EVAL_USER_ID})
        if db.get(User, EVAL_USER_ID) is None:
            db.add(User(id=EVAL_USER_ID, email=EVAL_USER_EMAIL,
                        hashed_password=hash_password("not-a-real-login")))
        db.flush()
        total = 0
        for meta in load_corpus():
            if only is not None and meta["doc_id"] not in only:
                continue
            raw = (DATASET / "corpus" / f"{meta['doc_id']}.txt").read_text()
            doc = Document(user_id=EVAL_USER_ID, title=meta["title"], raw_text=raw,
                           status="ready", source_filename=f"{meta['doc_id']}.txt",
                           source="paste", permissions="private", tags=[],
                           doc_metadata={"eval_doc_id": meta["doc_id"]})
            db.add(doc)
            db.flush()
            chunks = chunk_text(raw)
            vectors = embed_texts(chunks)
            for i, (c, v) in enumerate(zip(chunks, vectors, strict=True)):
                db.add(DocumentChunk(document_id=doc.id, user_id=EVAL_USER_ID, chunk_index=i,
                                     content=c, embedding=v,
                                     source="paste", permissions="private", tags=[],
                                     chunk_metadata={"eval_doc_id": meta["doc_id"]}))
            doc.chunk_count = len(chunks)
            total += len(chunks)
            print(f"{meta['doc_id']}: {len(chunks)} chunks", file=sys.stderr)
        db.commit()
    print(f"ingested {total} chunks")


if __name__ == "__main__":
    main()
