# TODO

| Priority | Proposed improvement | Practical benefit |
|---:|---|---|
| 1 | **Fast event import:** Forward a confirmation email or upload a ticket, agenda, or PDF | Users get value without manually entering everything or waiting for organizers |
| 2 | **Personal and team spaces:** Keep private notes while selectively sharing contacts, plans, and tasks | One product works for individuals and company representatives |
| 3 | **Complete event timeline:** Sessions, meetings, travel, venue details, tickets, and deadlines together | Helps users manage the whole day |
| 4 | **Memory across events:** Find someone previously met, their context, and unfinished commitments | Makes the app more valuable with repeated use |
| 5 | **Outcomes beyond sales:** Track learning goals, job opportunities, partnerships, and follow-ups | Supports ordinary participants as well as business teams |
| 6 | **Organizer and event ratings:** Let attendees rate events and their organizers | Helps users choose events and gives organizers actionable feedback |
| 7 | **Questions for organizers:** Let attendees submit questions they want event organizers to answer | Helps organizers address attendee needs and clarify important details |
| 8 | **Event expectations:** Let attendees record what they hope to learn, experience, or achieve at an event | Helps personalize event recommendations and track whether the event met their expectations |

## Implementation progress

- **Scope confirmed:** Implement all items in this roadmap and the remaining work in `BACKEND_TODO.md`.
- **Domain changes authorized:** Add models and migrations and update `diag.improved.plantuml` when required. Do not rebuild `diag.improved.png`.
- **Delivery:** Phased implementation on `feat/complete-roadmap`; update this section at each completed phase.
- **Current phase:** Event import and complete attendee timeline.
- **Completed:** Frontend/backend compatibility fixes were merged into `main` in PRs #140 and #141.
- **Completed in PR #142:** Editable profile settings; attendee QR pass codes, roster email/counts, check-in and undo; event staff assignment, roster and presence endpoints; live frontend attendance; event and organizer ratings with public aggregates and organizer-private comments.
- **Completed in the current phase:** Private attendee questions with organizer replies; private event expectations. Added PostgreSQL migration, API/UI flows, tests, and updated `diag.improved.plantuml` (PNG unchanged).
- **Remaining:** Fast event import; complete event timeline; personal/team spaces; cross-event memory; outcomes beyond sales; event updates/broadcasts; complete end-to-end validation.


