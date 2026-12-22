# Ticket board

Status of every ticket in [REQUIREMENTS.md](REQUIREMENTS.md), grouped by where it stands. Updated by the coordinator whenever a ticket starts, finishes or is blocked. Last updated 2026-12-22.

| Where it stands | Tickets |
|---|---|
| In progress | 9 |
| Not started (partly built) | 4 |
| Not started | 1 |
| Blocked (needs you) | 1 |
| Won't do | 2 |
| Done | 55 |
| **Total** | **72** |

## In progress (9)

- **CC-042** Prompt-injection hardening of the answer prompt - Done (mock-tested); live check pending
- **CC-043** Live Gemini verification - Partial (live run done once; see Live results)
- **CC-044** Live end-to-end smoke (Docker stack) - Blocked - needs key
- **CC-053** Error handler, CORS and security headers - Partial
- **CC-077** Frontend test and lint coverage - Partial
- **CC-082** `.env.example` and config reference accuracy - Partial
- **CC-100** CI pipeline - Partial (A9: all jobs green in GitHub Actions run 51031288601: both Python versions, `rabbitmq-integration`, t
- **CC-104** Observability - Partial (A9: criteria 1, 2, 5 and part of 3 and 4 done)
- **CC-111** Eval unit tests and CI smoke - Done-Untested

## Not started (partly built) (4)

- **CC-093** Documentation sync - Partial
- **CC-101** Backend image and Compose - Partial (A8 branch `ticket/A8-ci-docker`; A9 added the worker heartbeat and log rotation)
- **CC-103** Production deployment path - Partial
- **CC-127** Dependency audit - Partial (A8 branch `ticket/A8-ci-docker`)

## Not started (1)

- **CC-115** Final single test-split measurement - Not built

## Blocked (needs you) (1)

- **CC-112** Human review of the 150 evaluation questions - Blocked - needs the owner

## Won't do (2)

- **CC-062** Sessions - Won't do: superseded by Postgres refresh tokens
- **CC-092** Redis leftovers if Redis is not approved - Won't do: superseded (Redis is approved and used)

## Done (55)

CC-001, CC-002, CC-003, CC-004, CC-005, CC-010, CC-011, CC-012, CC-013, CC-014, CC-015, CC-016, CC-020, CC-021, CC-022, CC-023, CC-024, CC-025, CC-026, CC-030, CC-031, CC-032, CC-033, CC-034, CC-040, CC-041, CC-050, CC-051, CC-052, CC-054, CC-060, CC-061, CC-063, CC-070, CC-071, CC-072, CC-073, CC-074, CC-075, CC-076, CC-080, CC-081, CC-090, CC-091, CC-102, CC-110, CC-113, CC-114, CC-120, CC-121, CC-122, CC-123, CC-124, CC-125, CC-126
