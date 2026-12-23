# Glossary

How the names in this repository work, and what common phrases mean in precise terms.

## Names used in the docs

| Name | Meaning | Example |
|---|---|---|
| `CC-nnn` | A ticket in `docs/REQUIREMENTS.md` (CaseCompass). Numbers follow the order the tickets were written; they are not priorities. | CC-034 chunk permissions, tags and source |
| `T-<batch>-n` | A defect a tester found. The middle part is the batch or ticket that was being tested. | T-B1-6: slow Redis makes cache hits slower than no cache |
| `P<n>` | A proposal that needs the owner's approval. | P11 to P14 (Redis decisions, all decided) |
| `Q<n>` | A question the owner was asked, with the owner's answer. | Q10 refresh tokens |
| `N<n>` | A note on something already known. | N6 |
| Batch `A`, `B`, `C` | A group of related tickets. A = hardening (worker, auth, limits, CI), B = features (Redis cache, Cases pages), C = data (chunk metadata). A letter plus number (A1, B1) is one batch. | A3 documents API hardening |
| `ticket/<batch>-<name>` | The git branch for one ticket. | `ticket/C1-chunk-metadata` |
| `test/...`, `retest/...` | Branches a tester uses for its evidence. | |

## Owner phrases and their technical terms

| You say | Precise term |
|---|---|
| "Run the CI/CD before merging" | Wait for the GitHub Actions run on the branch to be green before merging (continuous integration; deployment is not automated here) |
| "The other session" | A subagent (the Agent tool) or a separate cloud session; we do not start separate sessions without asking |
| "Tuning" | Parameter tuning on the dev split of the evaluation set (ticket CC-114) |
| "Cache hit" | A search answer served from Redis without running the pipeline |
| "Stops being logged in" | Access token (15 min) and refresh token (7 days) expiry; refresh tokens are stored hashed in Postgres |
| "Dashboard" | `docs/metrics/dashboard.html`: token and time use of the AI agents (not part of the app) |
| "Merge to main" | A pull request from `main-9v676o` into `main`, after CI is green |
| "Rework" | Developer fix runs and tester retest runs caused by defects |

## Decisions recorded in this phase

- P11: cache hits still count against the per-user search limit (default 6 searches per minute, `SEARCH_RATE_LIMIT_PER_MINUTE`).
- P12: semantic cache matching stays off (exact repeats only).
- P13: the per-user documents version is stored in Postgres, not Redis.
- P14: login sessions are not stored in Redis.
