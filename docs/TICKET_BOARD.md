# Ticket board

Status of every ticket in [REQUIREMENTS.md](REQUIREMENTS.md), grouped by where it stands. Updated by the coordinator whenever a ticket starts, finishes or is blocked. Last updated 2026-12-22.

Defect rows (T-...) are tracked in REQUIREMENTS.md, not here. In flight now: D4 (backend defects, developer), D5 (CC-091, CC-127 and eval/CI hygiene defects, tester), R1 (independent retest of earlier fixes).

| Where it stands | Tickets |
|---|---|
| In testing (batch D5) | 2 |
| Not started (partly built) | 5 |
| Not started | 1 |
| Agent-reviewed, owner confirmation pending | 1 |
| Won't do | 2 |
| Done | 61 |
| **Total** | **72** |

## In testing (batch D5) (2)

- **CC-091** Windows hook paths in `.claude/settings.json` - Done-Untested
- **CC-127** Dependency audit - Partial (A8 branch `ticket/A8-ci-docker`)

## Not started (partly built) (5)

- **CC-044** End-to-end smoke (stub LLM without Docker; live LLM) - Partial: stub-LLM end-to-end Done-Tested and in CI (no Docker); the Docker compose run itself and a `docker co
- **CC-093** Documentation sync - Partial
- **CC-100** CI pipeline - Partial (A9: all jobs green in GitHub Actions run 51031288601: both Python versions, `rabbitmq-integration`, t
- **CC-101** Backend image and Compose - Partial (A8 branch `ticket/A8-ci-docker`; A9 added the worker heartbeat and log rotation)
- **CC-103** Production deployment path - Done-Tested (D9: nginx + certbot TLS compose run for real with a self-signed certificate; Let's Encrypt issuance not run)

## Not started (1)

- **CC-115** Final single test-split measurement - Not built

## Agent-reviewed, owner confirmation pending (1)

- **CC-112** Human review of the 150 evaluation questions - Agent-reviewed, owner confirmation pending (`docs/eval_question_review.md`)

## Won't do (2)

- **CC-062** Sessions - Won't do: superseded by Postgres refresh tokens
- **CC-092** Redis leftovers if Redis is not approved - Won't do: superseded (Redis is approved and used)

## Done (61)

CC-001, CC-002, CC-003, CC-004, CC-005, CC-010, CC-011, CC-012, CC-013, CC-014, CC-015, CC-016, CC-020, CC-021, CC-022, CC-023, CC-024, CC-025, CC-026, CC-030, CC-031, CC-032, CC-033, CC-034, CC-040, CC-041, CC-042, CC-043, CC-050, CC-051, CC-052, CC-053, CC-054, CC-060, CC-061, CC-063, CC-070, CC-071, CC-072, CC-073, CC-074, CC-075, CC-076, CC-077, CC-080, CC-081, CC-082, CC-090, CC-102, CC-104, CC-110, CC-111, CC-113, CC-114, CC-120, CC-121, CC-122, CC-123, CC-124, CC-125, CC-126
