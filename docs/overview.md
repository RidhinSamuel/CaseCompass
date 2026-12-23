# Overview: what it is, the problem, the approach

Background for [Case Compass](../README.md). Moved from the former single-file README (sections 1 to 4, numbering kept).

## 1. What it is

**Case Compass** is a full-stack **Retrieval-Augmented Generation (RAG)** application for legal research.

A lawyer, judicial officer or law student:

1. **uploads** judgments, case files or notes (PDF or pasted text), optionally tagged with a case ID;
2. the system **reads, splits and embeds** each document in the background;
3. the user **asks a question** in plain English ("What compensation did the court award for the delay?");
4. Case Compass **finds the most relevant passages in that user's own documents** using hybrid search (meaning + BM25 keywords, fused and re-ranked), and an LLM (Google Gemini) **writes an answer using only those passages**, returned together with the source passages and their scores.

Every user's documents are **private by construction**: each stored passage carries its owner's id, and every search is filtered by it in SQL, so one user's question can never retrieve another user's text, however similar it is.

## 2. The problem

Legal work is document-heavy. A single matter can involve dozens of long judgments, pleadings and contracts, and the answer to a question ("Was force majeure accepted?", "What interest rate was awarded?") is often one paragraph buried in one of them.

- **Keyword search** misses paraphrases ("compensation" vs. "interest for the delay").
- **A general chatbot** answers from its training data, may invent case law, and cannot see the user's private files.
- **Pasting files into a chatbot** doesn't scale past a few documents, and sends confidential material to a third party in full every time.

**Goal:** a tool that searches *your* documents by meaning as well as by exact terms, answers only from what it finds, shows where the answer came from, keeps each user's data isolated, and stays responsive when many large files are uploaded at once.

## 3. How it works (approach)

| Problem | Design choice |
|---|---|
| Find relevant passages by meaning | Split documents into ~800-character overlapping chunks, embed each with `all-MiniLM-L6-v2` (384-dim), store vectors in **PostgreSQL + pgvector** |
| Don't miss exact legal terms, names, section numbers | **Hybrid search**: dense vector search + **BM25** keyword search (computed in SQL), merged with **Reciprocal Rank Fusion**, then a **cross-encoder re-ranker** picks the final 5 |
| Know whether retrieval actually works | **RAGAS evaluation** on 150 labelled questions over 13 judgments; old vs new pipeline compared on a held-out test split ([evaluation](evaluation.md)) |
| Avoid made-up answers | LLM prompt restricts it to the retrieved passages and tells it to say *"I could not find that in your documents"* otherwise; the passages are returned to the UI as citations |
| Keep users' data separate | `user_id` copied onto every chunk; **every** retrieval query has `WHERE user_id = :current_user` |
| Uploads must stay fast | API saves the document and publishes a job to **RabbitMQ**; separate **worker** processes do the slow chunk + embed work and can be scaled horizontally |
| Run without paid embedding APIs | Embeddings run **locally** via ONNX Runtime and `tokenizers` (CPU or GPU); a Hugging Face Inference API backend is available as an alternative |
| PDFs | Text extracted with **PyMuPDF**; size, type and "is this really a PDF" checks; scanned and password-protected files are rejected with clear errors |

## 4. Screenshots

Captured from a real, fully local run: FastAPI + ingest worker + PostgreSQL/pgvector + RabbitMQ + the Vite dev server, with MiniLM embeddings and an open-source **Qwen2.5-3B-Instruct** model served locally (see [Run fully offline](deployment.md#run-fully-offline-with-an-open-source-llm)). The document is the included fictional judgment [`samples/Meera_Raghavan_v_Coastline_Builders.pdf`](../samples/Meera_Raghavan_v_Coastline_Builders.pdf).

**Asking a question:** the answer, followed by the exact passages it was built from, labelled "Match 1 of 5" and so on in ranked order (no percentage: the API `score` is a ranking value, not a probability).

![Search answer](screenshots/05-search-answer.jpg)

| Documents: uploaded PDF, ingested into 5 chunks | Dashboard |
|---|---|
| ![Documents](screenshots/03-documents.jpg) | ![Dashboard](screenshots/04-dashboard.jpg) |

| Privacy: a second user asks the same question and gets nothing | Register |
|---|---|
| ![Isolation](screenshots/07-isolation.jpg) | ![Register](screenshots/02-register.jpg) |

All retrieved passages: [`docs/screenshots/06-search-citations.jpg`](screenshots/06-search-citations.jpg)

