# Retrieval improvement plan (R1)

Status: a plan only. Nothing here is implemented, and no number below is a new
measurement unless it says so. Numbers come from `backend/eval/results/` (the dev
baseline, `summary_dev.md` and `tuning_ledger.md`) on branch `ticket/A6-eval-tuning`.
The test split was not read or run for this plan.

## 0. The short version

- The owner's targets are **recall >= 0.93** and **hit@5 >= 0.90** on the test split.
  Today (dev, 46 questions): recall 0.761, hit@5 0.826.
- **Hit@5 >= 0.90 is realistic** but needs real changes, not more parameter tuning
  (32 trials already showed that parameters alone do not help).
- **Recall >= 0.93 with only 5 passages is probably out of reach.** The only thing
  already measured that gets near is showing more passages (top 10 gives dev recall
  0.902). That is a decision for the owner (section 1.4).
- **100% is not a realistic target** (section 1).
- Best bets, cheapest first: blend the re-ranker with the fused order (free), try a
  stronger re-ranker and a better small embedding model (no LLM), then LLM-based query
  rewriting (needs the Gemini key). Agentic RAG, GraphRAG and parent-child chunks are
  ranked last, with reasons.

## 1. What is mathematically possible

### 1.1 Precision@5 has a hard cap

Precision@5 = (relevant passages among the 5 returned) / 5. A question can only have as
many hits as it has relevant passages. The README measures **1.33 relevant passages per
question on average** over the whole set, so the best possible precision@5 is about
**1.33 / 5 = 0.27**, not 1.0. Today's 0.200 is already about 75% of that cap.

On the dev split the cap is a little higher: reading the best per-question precision
seen across the 32 ledger trials gives roughly 0.30 (most questions have 1 relevant
passage, about a quarter have 2, and 3 dev questions have 5 or more). That is an
estimate from the ledger, not an exact count; the exact number needs the evidence-to-chunk
mapping from the database (`eval/common.py`), which is a one-minute dev-only check for
the first task below. The practical meaning: **precision@5 cannot be a goal.** It moves
only if you return fewer passages, and the owner's targets are recall and hit@5, not
precision. Returning more passages (top_k 8 or 10) makes precision *lower* (0.141 / 0.117
on dev) while recall rises. Keep reporting it, never optimise it.

### 1.2 Why 100% is not realistic

1. **The labels are not perfect.** The 150 questions were written by AI agents and only
   partly checked by a person (README caveat). A question can be answered by two
   passages, or by a near-copy in another judgment, while only one is marked relevant.
   Returning the other one counts as a miss.
2. **Relevance is a rule, not a truth.** A chunk is relevant only if it holds at least 50%
   of an evidence quote (README). Quotes cut across chunk boundaries lose out.
3. **Multi-passage questions** need two passages more than 1,500 characters apart, so a
   single question can need chunks that no query is "close" to both of.
4. **Paraphrase questions** are written to avoid the document's words. Search by words
   (BM25) cannot find them; a small embedding model finds only some.
5. **Small test set.** About 100 test questions (roughly 91 answerable) cannot tell 0.93
   from 0.90: the 95% interval is about +/- 0.07 at best.

### 1.3 A realistic ceiling

This is my judgment, not a measurement: with the techniques below stacked well,
**hit@5 around 0.90 to 0.94 and recall@5 around 0.82 to 0.90** on the test split is the
honest range. Exact 0.93 recall at k = 5 would need most multi-passage questions solved
completely, which no listed technique is likely to do. If the first half of the plan gives
nothing, stop and report that (section 3).

### 1.4 The question of k (needs an owner decision)

The targets say "hit@5", but "recall" has no k in the owner's words. The harness computes
recall over the 5 passages the LLM sees. Already measured on dev (no change to ranking,
only the cut): top 8 gives recall 0.870 and hit 0.913; top 10 gives recall 0.902 and hit
0.935 (`summary_dev.md`). So **hit >= 0.90 is reachable today by raising top_k to 8**, at
the price of about 60% more passage text per LLM prompt (tokens, latency, and more
chance the answer model gets distracted). Recommendation: report every variant at k = 5
(the headline) and at k = 8, and ask the owner whether k = 8 is acceptable as the product
setting. Do not hide that this changes what is measured rather than making the ranking
better.

## 2. Ranked list of experiments

Every experiment is run **on dev only** through `python -m eval.tune`, which appends to
`backend/eval/results/tuning_ledger.json` (append-only, dev-only, paired bootstrap
intervals, a decision per row). Trials that need a new knob first need `tune.py` to learn
that knob (task E0). "Expected effect" is reasoning, not measurement, and is marked
**unmeasured**.

What we know about the failures (from the A6 ledger): 8 of 46 dev questions have no hit in
the top 5. Six of the 8 are paraphrase questions, one is multi-passage, one is exact. In 3
of them the right chunk was in the fused top 5 and the **re-ranker pushed it out**; 2 were
at fused rank 6 to 7; 3 were at fused rank 10, 17 and 21 (the first stage itself is weak).
Also: the re-ranker barely helps recall on dev (RRF alone 0.750, with re-ranker 0.761, BM25
alone 0.772), so it is the first thing to question.

Costs below are per search at query time. Today a search costs one embedding of the
question (local), one SQL query, one cross-encoder pass over 30 chunks (p50 about 820 ms
total retrieval on the eval machine) and one Gemini call for the answer.

### E0. Preparation (no model, no LLM, no re-ingest)

- What: make `tune.py` accept new knobs and variants; add a dev-only "where is the right
  chunk" report for the 8 missed questions (rank in each branch, rank before and after the
  re-ranker, whether it is in the candidate pool at all); compute the exact dev
  precision cap; make the re-ranker score cache key include the **model name** (today it
  is keyed by query and passage only, so swapping the model would silently reuse the old
  model's scores and give a wrong result).
- Files: `backend/eval/tune.py`, `backend/eval/variants.py`, a small new dev-only
  script in `backend/eval/`.
- Cost to a user: none. Memory: none. Re-ingest: no.
- Why first: it tells us for each missed question whether the problem is the first stage
  or the re-ranker, which decides everything after it.

### E1. Blend the RRF order with the re-ranker score (cheapest, most promising)

- What: instead of sorting only by the cross-encoder, combine the two. Prefer a
  parameter-light, rank-based form: final score = 1/(k + fused_rank) + 1/(k + rerank_rank)
  (a second RRF), with k fixed at 60 to avoid a tuning knob. Optionally compare one
  weighted version (alpha x normalised fused score + (1 - alpha) x sigmoid score) with at
  most 3 values of alpha.
- Files: `backend/app/services/hybrid_search.py` (`apply_rerank`), `backend/app/core/config.py`
  (a mode switch), `backend/eval/tune.py`.
- Expected effect (**unmeasured**): targets exactly the 3 questions the re-ranker pushed
  out and possibly the 2 at fused rank 6 to 7. Best case +3 to +5 questions of hit@5
  (+0.07 to +0.11); worst case no change or a loss where the re-ranker was right.
- Cost: no extra latency, tokens, LLM calls or memory. Re-ingest: no.
- Risks: overfitting to 3 questions; the blend can pull in BM25 noise. The rank-based
  form has no free number, which limits that.

### E2. A stronger re-ranker (model swap, no LLM)

- What: set `RERANK_MODEL` to a bigger cross-encoder available in `fastembed`
  (candidates to check against the installed version's supported list: the 12-layer
  MiniLM, `BAAI/bge-reranker-base`, a Jina reranker). Start with the smallest step up.
- Files: `.env` setting, `backend/eval/tune.py` (model-aware cache, see E0), the Docker
  image (models are baked in at build time).
- Expected effect (**unmeasured**): P1 in `docs/REQUIREMENTS.md` says the re-ranker was the
  largest gain from V3 to V4 on MRR (+0.09), so a better one may help MRR and hit@5; for
  recall on dev it has been small so far. Possibly +2 to +4 questions.
- Cost: latency rises with model size (the current one is about 667 ms for 30 chunks on
  test; a base-size model can be 2 to 4 times slower, so p50 could reach 1.5 to 3 s;
  can offset by reranking 20 instead of 30). No tokens, no LLM. **Memory: this is the
  constraint.** The README budget is 2,004 of 2,048 MB used (2 workers x (580 + 2 x 200)
  + 44), so there are only about 44 MB spare. The current re-ranker adds roughly 170 MB
  per process already counted. A larger model adds maybe +100 to +600 MB per process
  (**unmeasured**; check the on-disk and resident size). That would need one fewer worker
  (`WEB_CONCURRENCY=1`), fewer PDF slots, or a bigger `mem_limit`. Say so before adopting.
- Re-ingest: no. Risks: memory budget; image size; slower.

### E3. A better small embedding model (re-embed, no LLM)

- What: swap `all-MiniLM-L6-v2` (384 dimensions) for another **384-dimension** model, for
  example `BAAI/bge-small-en-v1.5` if the installed `fastembed` lists it. Same dimension
  means no schema or HNSW index change, only a re-embed of every chunk. (A 768-dimension
  model needs migration of `vector(384)` and the index: do that only if a 384 model shows
  nothing.) Some models want a query prefix; that is a code detail to check in the model's
  documentation.
- Files: `backend/app/services/embeddings.py`, `backend/app/core/config.py`
  (`HF_EMBEDDING_MODEL`, `EMBEDDING_DIM`), `backend/eval/ingest.py`.
- Expected effect (**unmeasured**): dense alone is the weakest branch (recall 0.582 in the
  original ablation), and paraphrase questions are the weakest type, so this attacks the
  right problem. The final order is set by the re-ranker, so the gain is only in who
  reaches the candidate pool; I would expect +1 to +3 questions.
- Cost: query embedding time and memory grow slightly with model size (bge-small is a
  few times bigger than MiniLM-L6; about +50 to +100 MB per process, **unmeasured**, which
  already overruns the 44 MB spare if both workers take it). Re-ingest: **yes** for every
  user's documents in production (migration and re-embed job), and the semantic cache and
  its settings fingerprint change automatically.
- Risks: production re-embedding effort; a model that is a little better on dev and not
  on test.

### E4. Chunk size and overlap (re-ingest, no LLM)

- What: try 500/100 and 1,200/200 against the current 800/120. Smaller chunks are more
  precise for exact questions; larger ones keep multi-passage evidence together. The
  eval maps evidence to chunks at run time, so no dataset change is needed.
- Files: `backend/app/services/chunker.py` and its settings, `backend/eval/ingest.py`.
- Expected effect (**unmeasured**): small and double-edged. Q7 in the requirements was
  never answered, so this was never tried. It also changes how many chunks are relevant per
  question, so **precision and recall are not comparable across chunk sizes**; compare
  hit@5 and recall only, and read the MRR carefully.
- Cost: more chunks means a bigger index and a slower re-rank pass if chunks multiply.
  Memory: negligible. Re-ingest: yes (eval corpus only is a 15 s job).
- Risks: any gain is partly "easier labels" because chunk boundaries change the 50% rule.

### E5. Document-coherence boost (a metadata-boosting variant, no LLM)

- What: the ledger showed every question's evidence lies in one judgment (a per-document
  cap of 2 lost 0.239 of recall). So the opposite may help: after re-ranking, give chunks
  of the top-scoring document a small bump or add neighbouring chunks of the top hit.
  This is the only form of "metadata boosting" the data supports; boosting by tags or case
  is pointless because retrieval is already scoped (P7 in the requirements).
- Files: `backend/app/services/hybrid_search.py`, `backend/eval/tune.py`.
- Expected effect (**unmeasured**): may help the multi-passage group (recall 0.692, 13
  questions) and cost the questions that need chunks from two judgments.
- Cost: none at query time beyond a sort. Re-ingest: no.
- Risks: it is built from the shape of this dataset (one judgment per question). A real
  user asking "compare these two cases" would be hurt. Keep it only if the dev gain is
  clear and the README states the limit.

### E6. Query rewriting and keyword expansion (needs the Gemini key)

- What: one small LLM call turns the user's question into (a) a version with the legal
  terms a judgment would use and (b) optionally 2 to 3 alternative phrasings. Run
  retrieval for the original and the rewrites, merge the candidate lists with RRF, and
  re-rank against the **original** question so the final order still follows what the user
  asked.
- Files: new `backend/app/services/query_rewrite.py`, `backend/app/services/hybrid_search.py`,
  `backend/app/core/config.py`, a prompt in `rag.py`'s style, eval harness changes to cache
  the rewrite per question.
- Expected effect (**unmeasured**): 6 of the 8 dev misses and 19 of 46 questions are
  paraphrases, so this is the lever aimed at the largest group. Best case +3 to +5
  questions of hit@5.
- Cost per search: **+1 LLM call**, about 150 tokens in and 60 to 150 out; **+0.5 to 1.5 s
  latency** (Gemini Flash-Lite class); three searches run for the price of one embed plus
  SQL each (a few tens of ms) and one larger re-rank pool (+20 to 40% re-rank time).
  The global limiter `LLM_REQUESTS_PER_MINUTE` (default 10) now covers two calls per
  search, so the sustainable search rate halves. Memory: none. Re-ingest: no.
- Risks: a prompt-injection surface (the question text goes into another prompt; use a
  fixed instruction, a length limit, and treat the output as search text only); a rewrite
  that adds a wrong term and steers retrieval; rate-limit failures must fall back to the
  plain question. Evaluation must **cache each rewrite** (committed JSON keyed by question
  id and prompt version, temperature 0) so a tuning trial is repeatable and does not spend
  calls twice.

### E7. HyDE (hypothetical answer embedding; needs the key)

- What: ask the LLM for a short made-up answer passage, embed it, and use it as an extra
  dense query. Merge like E6. Best done in the same LLM call as E6 (one call returns both
  the rewrite and the hypothetical passage) to avoid a second call.
- Expected effect (**unmeasured**): helps the dense branch for paraphrases; a hallucinated
  fact can steer retrieval to the wrong judgment, which is a worse failure in a legal app.
- Cost: no extra call if merged with E6; +1 embedding. Run it only if E6 shows the LLM
  route helps at all, and only as an add-on column in the same trial, so the credit is
  clear.

### E8. LLM re-ranker over the top 10 (needs the key)

- What: one Gemini call reads the question and the top 10 chunks and returns an order or
  a relevance score for each (P8 in the requirements).
- Expected effect (**unmeasured**): could fix both "re-ranker pushed it out" cases and
  paraphrase ranking. But non-deterministic, so the eval must cache outputs; and an LLM
  that also writes the answer shares the same blind spots (P8 says to use a different
  model family for any *judge*; for ranking this matters less).
- Cost: +1 LLM call, about 2,500 to 3,000 tokens in, +1 to 2 s latency; changes the
  rate-limit math as in E6. Memory: none. Re-ingest: no.
- Risks: slow, costly, non-deterministic; position bias (the LLM favours early chunks).
  Rank it after E6 because it costs more and E1 and E2 already target the same misses.

### E9. Agentic (multi-step) retrieval (needs the key)

- What: after a first retrieval the LLM checks whether the passages are enough to answer,
  and if not writes a follow-up query (for example for the second passage of a
  multi-passage question). At most 2 rounds.
- Expected effect (**unmeasured**): the only listed idea aimed at the multi-passage group
  (13 dev questions, recall 0.692). P9 in the requirements already said "not recommended
  before P1 to P4". I agree: it adds calls and failure modes, and with 1 multi-passage
  miss on dev it cannot be tested with confidence.
- Cost per search: +2 to 4 LLM calls, +2 to 5 s latency, 3 to 8k extra tokens; quota
  burns 3 to 5 times faster. Memory: none. Re-ingest: no.
- Risks: loops and cost, harder to test, harder to secure. Only try after E6 shows an LLM in
  retrieval helps, and cap rounds at 2.

### E10. Parent-child chunks and structure-aware chunking (re-ingest)

- What: retrieve small chunks, return a larger surrounding passage (P3), or split by
  numbered paragraphs and sections (P4).
- Expected effect (**unmeasured**, and probably smaller than P3 claims): the multi-passage
  questions are defined as needing two passages **more than 1,500 characters apart**. A
  parent of 1,600 to 2,400 characters around one child usually contains only one of the
  two, so it mostly helps by giving the answer model more context, not by increasing
  recall. It also changes what a "retrieved unit" is, so the relevance mapping and every
  metric need a written rule before it can be compared.
- Cost: schema change (parent link), re-ingest, 2 to 3 times more text per LLM prompt.
  Memory at query time: none. Do it last, and only if multi-passage questions are the
  remaining gap.

### Rejected or not recommended

- **GraphRAG (P10):** 13 documents, no citation graph in the questions, largest build
  cost. Skip.
- **More parameter tuning** (`RRF_K`, `BM25_K1`, `BM25_B`, `RETRIEVAL_CANDIDATES` 20 to
  30): the ledger shows no effect. `RETRIEVAL_CANDIDATES` 100 and `RERANK_CANDIDATES` 20
  looked good only within noise (+0.043 and +0.054 against an interval of about +/- 0.11)
  and are not monotonic; do not rerun them as new ideas. They can be re-checked once, last,
  on top of the final pipeline.
- **A per-document cap and a minimum re-rank score:** already shown to hurt.
- **Embedding or re-ranker models bigger than the memory budget allows**, unless the owner
  accepts a larger container or one worker.

## 3. Order to run and the stop rule

Cheapest and most promising first. Each row is one or a few ledger trials.

| Step | Experiment | Needs key | Re-ingest | Why here |
|---|---|---|---|---|
| 1 | E0 preparation and failure trace | no | no | tells us which stage fails per question; fixes the model-blind cache |
| 2 | E1 blend with the re-ranker | no | no | free, aimed at 3 to 5 of the 8 misses |
| 3 | E2 stronger re-ranker (smallest step first) | no | no | one setting; check memory before adopting |
| 4 | E3 384-dimension embedding model | no | yes (eval corpus 15 s) | attacks dense and paraphrase misses |
| 5 | E4 chunk size and overlap | no | yes (eval) | cheap; never tried |
| 6 | E5 document-coherence boost | no | no | cheap; narrow, keep only with clear gain |
| 7 | E6 rewriting (and E7 HyDE in the same call) | yes | no | biggest group (paraphrase); first LLM step |
| 8 | E8 LLM re-ranker | yes | no | only if E6 shows LLM help; costs more |
| 9 | E9 agentic retrieval | yes | no | only if multi-passage recall is still low |
| 10 | E10 parent-child / structure chunking | no | yes | largest change; do last |

Order within a step: always compare against the **previous accepted pipeline**, not the
original baseline, so gains are not double-counted; stacking is explicit (for example
"E1 + E2").

**Stop rule (decide before starting):**
1. A change is accepted only if, on dev, it improves **at least 3 questions net** on
   hit@5 or recall by 0.04 or more, with **better : worse at least 3 : 1**, and there is a
   written mechanism (which failure it fixes). A change under one question's worth (0.01
   to 0.02) is not a signal (the ledger's existing rule, kept).
2. Stop the whole plan when **two consecutive experiments are rejected**, or at **40 new
   ledger trials**, or when dev hit@5 >= 0.93 and recall >= 0.90 with no regression
   (a margin above the targets, because test will be lower than dev).
3. Skip the LLM steps (7 to 9) if the no-LLM steps already clear that margin; an LLM call
   per search is a permanent cost.
4. If the best stacked pipeline is still under dev hit@5 0.88, stop and report that the
   targets are not honestly reachable with k = 5.

## 4. The overfitting risk, and how to reduce it

- **46 dev questions are very few.** The baseline's own 95% interval is about +/- 0.11.
  One question is worth 0.022 of hit@5. The test set is about twice as large.
- **32 trials have already been run on the same 46 questions**, and this plan will add up
  to 40 more. Picking the best of many tries on a small set finds noise (the winner's
  curse): a "+0.065" that is really three questions moving across the rank-5 line.
- **Looking at the 8 misses and designing a fix for them** (E1 and E5 especially) is
  fitting to them. The mechanism rule above is the guard: a change must be explainable
  without naming a question id.
- **One dev question (cap_08-q10) shares its evidence with a test question**, so a tiny
  amount of leakage exists; keep it out of any claim about "improvement".

Recommendations (in order of value):
1. **Write a second, fresh check set before tuning further.** Generate about 100 new
   questions (same four types, same verbatim-quote checker) from the same 13 documents,
   with a different random seed, in a new split name (for example `val`) that is not
   `dev` and not `test`. Do not look at them while choosing what to build. Run each finalist
   **once** on `val`. This roughly triples the evidence before the single test run and
   costs only subagent time.
2. **Add documents, not only questions.** 12 of 13 documents are Georgia construction and
   lease cases; a model that wins here may not win on other law. If a few more documents
   of different kinds (a contract, a statute extract) can be added with questions, do it.
3. **Audit the labels of the misses and a random sample of hits** (about 30 questions) by a
   person or by a different model, before tuning. A "miss" that is actually a second valid
   passage would otherwise drive wrong changes. Record this audit in the ledger; do not
   change dev labels after seeing results without noting it.
4. Report intervals for every accepted change, and treat anything whose interval includes
   zero as "not proven".

## 5. One final test-split run per variant

Mechanism (already in the code): `python -m eval.run --variant <name> --split test --final`.
`guard.py` refuses it without `--final` and refuses a second run of the same variant
(`results/final_run.lock.json`). The lock is per variant name, so a new pipeline needs a
new variant id (for example `v6`, `v7`) registered in `eval/variants.py`.

Plan:
1. **Before any test run**, write down (and commit) the exact finalists and the decision
   rule: finalists = the shipped pipeline (v4, for the like-for-like baseline under the
   new code), the best accepted stack, and, if the owner approves it, the same stack at
   top_k 8. At most **3** test runs in total.
2. Run each finalist once, in one sitting, with the frozen split and the same machine;
   record recall, hit@5, precision@5, MRR, nDCG and latency p50 and p95 at k = 5 and k = 8.
3. Report the result **whatever it is**, with paired bootstrap intervals against v4. If a
   target is missed, say so; do not run again or tune on the outcome. The earlier test-split
   files (`v0.json` to `v5.json`) are from an older run and are not a substitute.
4. For LLM variants the cached rewrites for test questions are created during that one
   run and committed with the result so it can be re-scored.
5. Update `README.md`, `.env.example`, `docs/REQUIREMENTS.md` (CC-115) and the PDF
   overview in the same commit as any changed behaviour, with the real measured numbers
   (project rule).

## 6. What needs a live LLM key and the call counts

A Gemini key exists as a network secret in this environment; it must never be printed or
committed, and the eval harness today has **no LLM code at all** (the README says no hosted
LLM is available in the evaluation environment), so a small cached-call module would be
added first. Default model `gemini-3.5-flash-lite` (the app's `GEMINI_MODEL`).

| Step | Needs key? | Calls on dev (46 answerable questions) | Calls on the final test run (about 91 answerable) |
|---|---|---|---|
| E0 to E5, E10 | no | 0 | 0 |
| E6 rewriting (+E7 HyDE in the same call) | yes | about 46 per prompt version, up to 3 versions, so about 140 | about 91 per accepted variant |
| E8 LLM re-ranker | yes | about 46 per prompt version, up to 2 versions, so about 90 | about 91 |
| E9 agentic (up to 2 rounds) | yes | about 46 x 3 = 140 per version, 2 versions, so about 280 | about 270 |
| **Total if all are tried** | | **about 500** | **about 450** (three finalists with LLM steps would need about 270 to 450 depending on stacking) |

Each call is small (about 150 to 3,000 tokens in, 60 to 300 out), so the whole plan is
well under 2 million tokens. Calls are cached on disk by (question id, prompt version), so a
re-score costs no calls. The free tier's per-minute limit may force pacing (about 10 calls a
minute at the app's own limiter default, so 500 calls is about 50 minutes; slower if the
key's quota is lower: check the quota before starting and stop on the first quota error
instead of retrying in a loop).

Per-search production cost of the LLM steps (if adopted): E6 adds 1 call, E8 adds 1,
E9 adds 2 to 4, on top of the one answer call. The existing global cap
`LLM_REQUESTS_PER_MINUTE` would then allow proportionally fewer searches.

## 7. Open questions for the owner

1. Is k = 8 (or 10) acceptable as the product setting if the ranking work falls short of
   0.93 recall at k = 5? (Section 1.4.)
2. Is a memory increase (a bigger container, or one worker instead of two) acceptable if a
   stronger re-ranker or embedder needs it? (E2, E3.)
3. Is an extra LLM call per search acceptable (latency, quota), if E6 wins?
4. May a fresh `val` question set and a label audit be created before more tuning?
   (Section 4.)
