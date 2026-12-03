# UAT dry run: retest

Release 2026.12.01-w17 · 2026-12-02T01:22:51.943Z · 12/12 passed

| ID | Scenario | Role | Criterion | Result | Actual | Interactions | Seconds |
|---|---|---|---|---|---|---|---|
| UAT-01 | Submit a valid ticket and see its reference | Requester | AC-1, AC-3 | **Pass** | HD-2026-000034 created, assigned to Ari Accounts; visible in My tickets: true; 6 interactions | 6 | 13.3 |
| UAT-02 | Get clear messages for missing fields; nothing is sent | Requester | AC-2 | **Pass** | messages shown: 3/3 (Choose a category; Subject must be at least 5 characters; Description must be at least 10 characters); tickets before/after: 34/34 | 3 | 10.5 |
| UAT-03 | Agent starts work and resolves with a note | Agent | AC-4 | **Pass** | status resolved, note "Cleared the LMS cache and re-linked the gradebook.", 5 interactions | 5 | 16.9 |
| UAT-04 | Requester confirms the fix and the ticket closes | Requester | AC-4 | **Pass** | both buttons offered: true; status closed; history: open → assigned → in_progress → resolved → closed | 2 | 10 |
| UAT-05 | Requester says "Not fixed" and the agent is told | Requester | AC-5 | **Pass** | status in_progress; ticket.reopened queued for agent: true | 4 | 13.4 |
| UAT-06 | Supervisor reassigns a ticket to another agent | Supervisor | AC-3 | **Pass** | now assigned to Nico Network; previous agent gets HTTP 404 | 3 | 15.8 |
| UAT-07 | Supervisor finds an older ticket by reference | Supervisor | AC-6 | **Pass** | HD-2026-000003 found (search by reference); 34 tickets exist, list shows the newest 20 only unless paged; 5 s | 1 | 7.9 |
| UAT-08 | Overdue ticket is marked Escalated on list and page | Supervisor | AC-7 | **Pass** | found via search; list: true; ticket page: true; supervisor notified: true | 2 | 25 |
| UAT-09 | Supervisor retries a failed notification | Supervisor | AC-8 | **Pass** | dead letter listed: true; after Retry: pending (manual retry by user #6) | 2 | 12.9 |
| UAT-10 | Requester and agent cannot open tickets that are not theirs | Requester / Agent | AC-9 | **Pass** | student HTTP 404, other agent HTTP 404, details leaked: false, shown in agent list: false | 0 | 15.1 |
| UAT-11 | Outage shows a safe message; Try again recovers | Requester | AC-10 | **Pass** | safe message: true; reference shown: true; recovered without new sign-in: true | 2 | 19 |
| UAT-12 | Submit a ticket at 375 px width | Requester | AC-11 | **Pass** | ticket created: true; horizontal overflow: false | 6 | 27.3 |
