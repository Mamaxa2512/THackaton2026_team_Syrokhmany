# TODO

| Priority | Proposed improvement | Practical benefit |
|---:|---|---|
| 1 | **Personal and team spaces:** Keep private notes while selectively sharing contacts, plans, and tasks | One product works for individuals and company representatives |
| 2 | **Memory across events:** Find someone previously met, their context, and unfinished commitments | Makes the app more valuable with repeated use |

## Implementation progress

- **Scope confirmed:** Implement accepted items in this roadmap and `BACKEND_TODO.md`. The complete event timeline and participant outcomes are explicitly out of scope.
- **Domain changes authorized:** Add models and migrations and update `diag.improved.plantuml` when required. Do not rebuild `diag.improved.png`.
- **Delivery:** Phased implementation on `feat/complete-roadmap`; update this section at each completed phase.
- **Current phase:** Event updates and organizer broadcasts.
- **Completed:** Frontend/backend compatibility fixes were merged into `main` in PRs #140 and #141.
- **Completed in PR #142:** Editable profile settings; attendee QR pass codes, roster email/counts, check-in and undo; event staff assignment, roster and presence endpoints; live frontend attendance; event and organizer ratings with public aggregates and organizer-private comments.
- **Completed in the current phase:** Private attendee questions with organizer replies; private event expectations. Added PostgreSQL migration, API/UI flows, tests, and updated `diag.improved.plantuml` (PNG unchanged).
- **Completed in this phase:** Public event update feeds, per-event notification preferences, and organizer broadcasts with attendee/plan targeting and queued email/Web Push delivery.
- **Remaining:** Personal/team spaces; cross-event memory; complete end-to-end validation.


