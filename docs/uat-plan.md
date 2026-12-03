# Week 17 UAT Plan: Scope, Roles and Acceptance Criteria (Topic 1, Activity 1)

Project 16, IT Help Desk Ticket Router. Release under test: **`2026.12.01-w17`** (Week 17 folder), environment **UAT** = API `http://127.0.0.1:8017`, web app `http://localhost:5017`, fictional data reset before each session (`php artisan migrate:fresh --seed` + `helpdesk:seed-workload --requesters=2 --tickets=30`).

## 1. Validated process and scope

**In scope:** the bounded workflow approved in Week 13: ticket submission → rule-based categorisation and assignment → agent response and resolution → requester confirmation → closure, plus SLA escalation, reassignment, and supervisor handling of failed notifications.

**Out of scope for UAT:** performance (Week 16 evidence), security penetration (Weeks 14–15), the email-gateway integration (machine-to-machine, covered by contract tests), and attachments or chat (never approved).

UAT checks **fitness for the office's process**. The technical verification (PHPUnit, Flutter tests, load tests) stays separate and is reported in section 3 of the Week 17 report.

## 2. Roles and responsibilities

| Role | Who (controlled data) | Responsibility in UAT |
|---|---|---|
| **Business owner / acceptance authority** | Help desk supervisor (partner office) | Approves the criteria, decides on each finding (fix now / defer / reject), signs the acceptance record |
| Requester tester | A student and an employee volunteer (`student@`, `employee@example.test`) | Runs UAT-01, 02, 04, 05, 10, 11, 12 |
| Agent tester | A support agent (`agent.network@`, `agent.hardware@example.test`) | Runs UAT-03, 06 |
| Supervisor tester | Help desk supervisor (`supervisor@example.test`) | Runs UAT-06, 07, 08, 09 |
| Facilitator / recorder | Student developer | Prepares data and environment, reads the scenario, **does not coach**, records observations and timings, logs findings |
| Instructor | Course instructor | Accepts the evidence for grading |

## 3. From vague statements to measurable criteria (Activity 1)

| # | Vague statement from the office | Measurable acceptance criterion | Decision maker | Evidence needed |
|---|---|---|---|---|
| AC-1 | "Submitting a ticket should be easy." | A first-time requester submits a valid ticket in **≤ 2 minutes, ≤ 6 interactions**, without help, and sees its reference (`HD-YYYY-NNNNNN`) in "My tickets". | Supervisor | UAT-01 timing and screenshot; ticket row in DB |
| AC-2 | "It should tell people what they did wrong." | Every required field left empty or too short shows a message **under that field**, and **no request is sent** until it is fixed. | Supervisor | UAT-02 screenshot; API log has no POST |
| AC-3 | "Tickets should go to the right person." | A new ticket is **assigned automatically within the same request** to an active agent of the matching specialisation (or any active agent). The requester can see who has it. | Supervisor | UAT-01/03: agent name on the list; `assigned` event |
| AC-4 | "Agents must be able to close the loop." | An agent can move their ticket **Assigned → In progress → Resolved with a note** in ≤ 4 interactions. The requester then sees **Confirm fixed / Not fixed**. | Supervisor | UAT-03/04 screenshots; events |
| AC-5 | "Users should be able to say it is not fixed." | "Not fixed" returns the ticket to **In progress** and queues a notification to the agent. | Supervisor | UAT-05: status + outbox row `ticket.reopened` |
| AC-6 | "Supervisors must see everything." | The supervisor can **find any ticket, including older ones beyond the first screen**, by reference within **30 seconds**. | Supervisor | UAT-07 timing and screenshot |
| AC-7 | "Late tickets must not be forgotten." | A ticket past its SLA is shown as **Escalated** on the list **and** on the ticket page, and the supervisor receives an escalation notification. | Supervisor | UAT-08 screenshots, outbox row |
| AC-8 | "If a message fails, someone must know." | A permanently failed notification appears under **Notifications needing review**. The supervisor can **Retry** or **Dismiss with a note**, and the outcome is recorded. | Supervisor | UAT-09 screenshot, `resolution_note` |
| AC-9 | "People must not see other people's tickets." | A requester requesting another person's ticket id gets **"not found"** (404, no details). An agent sees **no work buttons** on tickets assigned to others. | Supervisor + instructor | UAT-10 API record and screenshot |
| AC-10 | "When it is down, it should not look broken." | During an outage the user sees a **plain-language message with a reference** and a **Try again** that works after recovery, **without signing in again**. | Supervisor | UAT-11 screenshots |
| AC-11 | "It must work on a phone browser." | At **375 px** width the requester can submit a ticket with **no horizontal scrolling or clipped fields**. | Supervisor | UAT-12 screenshot |

## 4. Acceptance thresholds

* **Accept:** every High-severity finding is fixed and retested; Medium findings are fixed or have an approved deferral with a date; at least 10 of 11 criteria are passed in the retest.
* **Conditional accept:** one Medium criterion is open with an approved workaround.
* **Reject:** any High finding open, any finding that exposes another person's data, or data loss.

Severity: **High** blocks the workflow or exposes data · **Medium** has a workaround but costs time or causes confusion · **Low** is cosmetic.
Classification: **Defect** (does not meet an agreed criterion) · **Change request** (new or changed requirement) · **Question/training**.

## 5. Session procedure (no coaching)

1. Reset the data, then check `/health` is 200 and shows `release 2026.12.01-w17`.
2. Give the tester the scenario card only (goal and starting point, not the steps). Start the timer.
3. The facilitator observes and notes hesitation, errors and comments, and answers only "what would you expect to do?".
4. Record the result (Pass / Fail / Pass with comment), the time, and a screenshot. Log each finding in `uat-findings.md` with an id, severity, class and owner.
5. After the session the acceptance authority decides each finding's disposition. Approved fixes are retested with the same scenario card.
