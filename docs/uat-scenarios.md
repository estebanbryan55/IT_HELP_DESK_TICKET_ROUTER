# Week 17 UAT Scenario Cards

The tester gets the **card only**: goal, role, account and starting point. Steps are listed here for the facilitator and for the dry-run driver (`tools/uat-run.mjs`). Data is reset before each session (see `uat-plan.md`). Lab password for all fictional accounts: `Demo-Pass-2026!`.

| ID | Card given to the tester | Role / account | Criterion | Expected result |
|---|---|---|---|---|
| UAT-01 | "The LMS gradebook shows a blank page. Report it." | Requester · `student@example.test` | AC-1, AC-3 | Ticket created with a reference, shown in My tickets with the assigned agent; ≤ 6 interactions, ≤ 2 min |
| UAT-02 | "Try to send a ticket without filling the form properly." | Requester · `student@` | AC-2 | A message under each wrong field; nothing is sent |
| UAT-03 | "A new ticket was assigned to you. Work on it and resolve it." | Agent · the routed agent | AC-4 | In progress, then Resolved with a note, ≤ 4 interactions after opening |
| UAT-04 | "Your ticket was fixed. Close it." | Requester · `student@` | AC-4 | Confirm fixed / Not fixed offered; Closed; history shows every step |
| UAT-05 | "The projector still does not work after the fix." | Requester · `employee@example.test` | AC-5 | Back to In progress; agent notification queued |
| UAT-06 | "Hana is away. Give the keyboard ticket to Nico." | Supervisor · `supervisor@example.test` | AC-3 | Assigned to Nico; Hana can no longer open it |
| UAT-07 | "A student calls about ticket HD-2026-000003. Find it." | Supervisor | AC-6 | Found within 30 s |
| UAT-08 | "Check which tickets are late and look at the Wi-Fi one." | Supervisor | AC-7 | Escalated on the list **and** on the ticket page; supervisor was notified |
| UAT-09 | "A notification could not be delivered. Deal with it." | Supervisor | AC-8 | Listed under Notifications needing review; Retry (or Dismiss with a note) recorded |
| UAT-10 | "Try to open someone else's ticket." | Requester `student@`, agent `agent.accounts@` | AC-9 | "Not found" (404), no details; not listed |
| UAT-11 | "The service goes down while you are using it." | Requester · `student@` | AC-10 | Plain message with reference; Try again works after recovery without signing in |
| UAT-12 | "Report a Wi-Fi problem from your phone." | Requester · `employee@` (375 px) | AC-11 | Ticket created; no horizontal scrolling |

## Facilitator steps (summary)

1. **UAT-01:** New ticket, Category: Software, Subject, Description, Submit. Check that the reference and agent appear in the list.
2. **UAT-02:** New ticket, type "pc" as the subject, Submit. Check the three messages and that the database ticket count is unchanged.
3. **UAT-03:** Open the ticket, Start work, Resolve, type the note, Confirm.
4. **UAT-04:** Open the ticket, Confirm fixed. Check the history.
5. **UAT-05:** The agent resolves the projector ticket first (setup). Then Not fixed, type the note, Confirm. Check the outbox row `ticket.reopened`.
6. **UAT-06:** Open the keyboard ticket, Reassign, choose Nico Network. Check that Hana gets 404.
7. **UAT-07:** Find the reference (scroll / Load more / search).
8. **UAT-08:** Find the Wi-Fi ticket, then check the list badge, the page chip, and the outbox row `sla.breach` for the supervisor.
9. **UAT-09:** Operations, Notifications needing review, Retry.
10. **UAT-10:** API requests with the other accounts' tokens; the agent's list.
11. **UAT-11:** Restart the API with the database missing, Refresh, read the message; restore it, Try again.
12. **UAT-12:** Set the browser to 375 px, sign in, New ticket, fill in the form, Submit.
