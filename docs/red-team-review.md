# Week 18 Activity 1: Red-Team Review of the Evidence Map and Demo Plan

**Method.** The course asks for a peer red-team review. No peer team was assigned for this individual project, so the review was done as a structured **self red-team**: each claim in the draft evidence map, demo script and weekly READMEs was challenged with four questions. Is it supported by a file? Is a test missing? Is ownership clear? Is there a recovery gap? The findings and the changes made are below. A peer review would still add independent judgement; this is recorded as a limitation.

| # | Claim or plan item (draft) | Challenge | Finding | Change made |
|---|---|---|---|---|
| R1 | "UAT passed 12/12" (draft README) | Who accepted it? | **Unsupported claim**: dry run, no stakeholder | Wording changed everywhere to "UAT dry run 12/12; stakeholder sign-off pending"; evidence map rates it ◐ |
| R2 | "Performance is fine" | On what, for whom? | Overgeneralised | Always cited with the conditions: "p95 < 100 ms at 20 users, staging-like settings, one laptop" |
| R3 | "Automation done in Week 13" | Is it in the **final** backend? | Gap: the Week 13 automation was in a different backend | Map cites the Week 16 re-implementation and tests (OPS-01..15) |
| R4 | Demo step "show access control" | How, exactly, live? | Missing executable step; risky to type a token | `tools/demo-access-check.sh` (prints status and body only, never the token) |
| R5 | Demo starting state | Reproducible after a mistake? | Recovery gap: manual setup took minutes | `php artisan helpdesk:demo-reset` (tested: `Week18DemoResetTest`, 3 tests) |
| R6 | "The fallback is screenshots" | Which ones, and do they match the script? | Gap: old screenshots from different weeks did not tell one story | `tools/demo-rehearsal.mjs` records the exact demo story → `evidence/demo-fallback/index.html` (13 steps, offline) |
| R7 | Environment readiness on the day | Who checks what? | Missing checklist | `tools/demo-preflight.sh` (PASS/FAIL per item) |
| R8 | "Logs show everything" | Can a reviewer see the link? | Unsupported without a concrete example | Demo step 13 shows one correlation id across the log lines (fallback 13.jpg) |
| R9 | Monitoring "alerts" | Owner of each alert? | Already owned in the runbook | No change; cited in the defense notes |
| R10 | Individual contribution | Evidence that the student can modify the code? | Weak: no concrete list | `reflection-and-handover.md` §2 names the artifacts and a live-change offer |
| R11 | Limitations at the end of the demo | Shown or only in documents? | Risk of overstating readiness | Demo step 15 states them aloud |
| R12 | Rate limit during the demo (many logins) | Could the demo lock itself out? | Possible: 5 logins/min per email | Separate role windows prepared; recovery row added to the demo script |

**Outcome:** 12 issues raised, 11 changed, 1 confirmed as already sufficient. Re-check: `evidence/02-demo-preflight.txt` (0 failures) and the rehearsal (13/13 steps).
