# Data model

Section 7 of the former single-file README.

## 7. Data model

```
users ──< documents ──< document_chunks
  └──< refresh_tokens
```

| Table | Key columns |
|---|---|
| `users` | `id` (UUID), `email` (unique), `full_name`, `hashed_password` (bcrypt), `is_active`, `docs_version` (bigint, default 0: changes whenever the set of the user's searchable documents changes, see the query cache) |
| `refresh_tokens` | `id`, `user_id` → users (cascade), `token_hash` (SHA-256 of the random refresh token, unique; the token itself is never stored), `expires_at`, `revoked`, `created_at` |
| `documents` | `id`, `user_id` → users (cascade), `case_id`, `title`, `source_filename`, `mime_type`, `raw_text`, `status` (`pending → processing → ready / failed`), `chunk_count`, `doc_metadata` (JSONB, e.g. `page_count`; the worker keeps `ingest.attempts` and, on failure, `ingest.error`, `ingest.code` here), `permissions` (`private`), `tags` (`text[]`), `source` (`upload` / `paste`) |
| `document_chunks` | `id`, `document_id` → documents (cascade), **`user_id`** and `case_id` (denormalised for filtering), `chunk_index`, `content`, `embedding vector(384)`, `content_tsv` (generated `tsvector`), `content_len` (generated lexeme count, for BM25), `chunk_metadata` (JSONB), **`permissions`** (`private`, `CHECK`), **`tags`** (`text[]`, GIN index `ix_chunks_tags`), **`source`** (`upload` / `paste`, `CHECK`) |

All tables have `created_at` / `updated_at`. Schema is managed with **Alembic** (`backend/alembic/versions/`): `0001_initial` creates the tables, enables the `vector` extension and adds the indexes; `0002_hnsw_vector_index` replaces the original IVFFlat vector index with HNSW, which stays accurate as data grows; `0003_bm25_columns` adds the generated `content_tsv` / `content_len` columns, a GIN index on `content_tsv` and a `(user_id, case_id) INCLUDE (content_len)` index for BM25; `0004_unique_chunk_index` makes `(document_id, chunk_index)` unique; `0005_refresh_tokens` adds the `refresh_tokens` table; `0006_users_docs_version` adds `users.docs_version` (it sets `lock_timeout = 10s` for its transaction, so a long transaction holding `users` makes it fail fast instead of queueing every request behind it; rerun it when the lock is free); `0007_chunk_metadata` adds `permissions`, `tags` and `source` to `documents` and `document_chunks` (backfill: `permissions = 'private'`, `tags = '{}'`, `source = 'upload'` for a PDF document (`mime_type = 'application/pdf'` or a filename ending in `.pdf`) and `'paste'` for the rest, chunks take their document's source; tested on a database that already holds chunks, with downgrade and upgrade again).

Deleting a document deletes its chunks (`ON DELETE CASCADE`). `raw_text` is kept so a failed ingestion can be retried without re-uploading.

