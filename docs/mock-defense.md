# Week 18 Activity 2: Timed Mock Defense

Format: 4 parts of 2 minutes each, timed. The answers are written as the student would say them; rehearse aloud and adjust to your own words. The aim is to explain one trade-off, diagnose one failure, interpret one piece of evidence, and name one residual risk.

## Part 1: One design trade-off (2 min): transactional outbox vs sending in the request

> "When a ticket is assigned, the agent must be told. Sending the email inside the request is simpler, but then a slow or broken relay makes the requester wait or fail, and a crash after the commit loses the message. I write the notification into the `notification_outbox` table **in the same transaction** as the ticket change, so either both happen or neither does. A scheduled dispatcher sends it with up to four attempts and backoff with jitter, and anything it cannot deliver goes to a dead letter for the supervisor.
> The cost: delivery is at-least-once, so the relay must de-duplicate by the Idempotency-Key I send. Notifications can also be up to a minute late. Evidence: OPS-01 to OPS-05, and the controlled relay failure in Week 16 evidence 05, where all four predictions held."

## Part 2: Diagnose one failure (2 min): "agents stopped getting assignment notifications"

> "First, `/health`: if `notifications` says `attention`, there are dead letters, so I open Operations and read `last_error_code`. A 4xx means the relay is rejecting, for example a wrong mailbox: fix it and press Retry. If `scheduler` says `stale`, the dispatcher is not running at all: start `schedule:work` or the cron entry, and the backlog drains because the dispatcher now sends batches for up to 40 s per run. If neither, I search `laravel.log` for `notification.retry_scheduled` to see whether the relay is timing out. I would confirm the fix by watching the next `dispatch-notifications` job in `/ops/jobs` show `sent`."

## Part 3: Interpret one piece of evidence (2 min): the breach-storm chart

> "Figure 3 in the Week 16 report shows p95 per 10 seconds during the peak load while the SLA scan raised about 1,700 breaches. With chunking alone, one bucket reached 10 seconds and three requests failed. Every authenticated request also writes, for the token's last-used time and the rate-limit counter, so the job blocked users. With the cap of 200 new alerts per run, the same storm produced no errors and a worst bucket of 609 ms.
> What it does **not** show: behaviour on MySQL, or longer than three minutes. It is a single trial on one laptop, so I treat the 609 ms as indicative, not as a guarantee."

## Part 4: One residual risk (2 min): single database, never run on MySQL

> "All measurements and the locking fixes are SQLite-specific. MySQL has row-level locking, so contention will look different. It might be better, but the IMMEDIATE-transaction fix does not carry over. Until I migrate and repeat the Week 16 workload on the pilot server, the readiness stays conditional. Mitigation now: daily backups with a tested restore, and readiness monitoring. Next step: the M1 backlog item, about one to two days."

## Self-assessment after rehearsal

| Part | Time used | Clear? | Evidence named? | Improve |
|---|---|---|---|---|
| 1 | ____ | ☐ | ☐ | |
| 2 | ____ | ☐ | ☐ | |
| 3 | ____ | ☐ | ☐ | |
| 4 | ____ | ☐ | ☐ | |
