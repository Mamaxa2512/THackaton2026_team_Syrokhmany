# AGENTS.md

Rules and context for agents and developers working on **Digital Event Experience**.
Read this file before any task. If a task contradicts it, ask first.

---

## 1. What this product is

An event platform built primarily for **Deutsche Telekom** events: public catalog, attendee registration,
a personal agenda plan, notifications, organizer teams, staff tasks, and a read-only on-site perks catalog.
A mobile-first PWA.

### Locked product decisions

Do not revisit these without an explicit request:

- **Browsing is public.** The catalog, event page, and agenda are available without signing in.
- **Email is the identity.** An attendee signs in with a one-time code sent by email and has no password.
  `passwordHash` is optional and mainly exists for organizers.
- **Event registration** creates an `EventRegistration` — not a booking and not a ticket.
- **`AgendaSelection` is a personal plan, not a booking.** No capacity, no waitlist, no seat guarantee.
- **An organizer is a team.** `Organizer` owns events; `EventStaff` grants access to a single event.
- **Event phase is not stored.** `upcoming / live / ended` is derived from `startAt` / `endAt`.
- **No pre-publication moderation.** Event statuses are `DRAFT / PUBLISHED / CANCELLED`.
- **PWA with read-only offline support.** Manifest, installability, Web Push, precached app shell,
  and `localStorage`-persisted TanStack Query cache so attendees can view cached schedules offline.
- **On-site perks are a read-only catalog.** `EventPerk` lists merch, drinks, food,
  and services available at the venue. No claims, no stock tracking, no reservations, no payments.
- **Notifications:** email is the default channel, Web Push is optional. Push is per-slot,
  email is a digest; changes and cancellations go out immediately.
- **Out of scope:** payments, paid tickets, seat booking, waitlist, chat,
  hackathon judging, merch orders and stock.

The domain model lives in `diag.improved.plantuml`. It is the source of truth.
**Do not rebuild the PNG (`diag.improved.png`).** If you change the model, edit the `.plantuml`
file and say so.

---

## 2. Stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.14, FastAPI, SQLAlchemy 2.0 (async), asyncpg, Alembic, Pydantic v2 |
| Backend tooling | uv, ruff, mypy, pytest, pytest-asyncio, httpx |
| Frontend | React, Vite, TypeScript (strict), TanStack Query, React Router |
| UI | Tailwind CSS, shadcn/ui when needed |
| Forms | react-hook-form + zod |
| PWA | vite-plugin-pwa, Web Push (VAPID) |
| DB | PostgreSQL 16 |
| Email (dev) | Mailpit |
| Containers | Docker Compose |

The frontend package manager is **bun**. Do not mix in npm/pnpm/yarn.
The backend package manager is **uv**. Dependencies go only through `pyproject.toml` + `uv.lock`.

---

## 3. Repository layout

Current state: `backend/src` and `frontend` are initialized scaffolds.
Target layout:

```
/
├── AGENTS.md
├── README.md
├── docker-compose.yml
├── .env.example
├── diag.improved.plantuml
├── backend/
│   └── src/
│       ├── pyproject.toml
│       ├── alembic.ini
│       ├── alembic/
│       │   └── versions/
│       ├── app/
│       │   ├── main.py        # app factory and lifespan
│       │   ├── api.py         # assembly of /api/v1 routers
│       │   ├── core/          # config, errors, logging, security, health
│       │   ├── db/            # declarative base, engine, session
│       │   ├── users/         # User, PushSubscription
│       │   ├── auth/          # AuthToken, AuthSession, sign-in
│       │   ├── organizers/    # Organizer, OrganizerMembership, EventStaff
│       │   ├── events/        # Event, Venue, Room, EventPerk
│       │   ├── agenda/        # AgendaItem, Session, TimeSlot, Speaker
│       │   ├── participation/ # EventRegistration, AgendaSelection
│       │   ├── tasks/         # Task
│       │   └── notifications/ # ScheduledNotification, channels, worker
│       └── tests/
│           ├── conftest.py
│           ├── users/
│           ├── auth/
│           ├── organizers/
│           ├── events/
│           ├── agenda/
│           ├── participation/
│           ├── tasks/
│           ├── notifications/
│           └── integration/   # flows that span several domains
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── tsconfig.json
    └── src/
        ├── app/       # router, providers
        ├── pages/     # pages
        ├── features/  # features (auth, agenda, tasks, notifications)
        ├── entities/  # domain models/types
        └── shared/    # api, ui, lib, i18n
```

The backend is **domain-driven**. Each domain is a package with the same
internal shape, and files appear as the domain grows:

```
app/<domain>/
├── models.py        # SQLAlchemy models of the aggregate
├── schemas.py       # Pydantic request / response
├── repository.py    # `<Domain>Repository` class: queries for this aggregate only
├── service.py       # `<Domain>Service` class: use cases and transaction boundary
├── router.py        # HTTP, no business logic
├── dependencies.py  # service providers (`get_x_service`, `XServiceDep`) and access checks
└── exceptions.py    # domain errors (when needed)
```

`main.py` moves from `backend/src` to `backend/src/app/main.py`.

---

## 4. Backend rules

### Domains and layers

Everything about one aggregate lives in one package. Inside a domain the flow is:

```
router (HTTP) → service (use case) → repository (data)
```

Dependency direction is one-way. A domain may import `core`, `db`, and the **service**
of a lower domain — never another domain's `repository` or `models`.
SQLAlchemy relationships across domains use string names and `TYPE_CHECKING`
to avoid circular imports.

```
core, db
  ↑
users
  ↑
auth
  ↑
organizers
  ↑
events
  ↑
agenda
  ↑
participation
  ↑
tasks
  ↑
notifications
```

- `users` — profile, devices and personal settings (`User`, `PushSubscription`).
- `auth` — sign-in mechanics (`AuthToken`, `AuthSession`, codes, passwords). Depends on `users`.
- `organizers` — teams and access (`Organizer`, `OrganizerMembership`, `EventStaff`).
- `events` — catalog and venue (`Event`, `Venue`, `Room`, `EventPerk`).
- `agenda` — program (`AgendaItem`, `Session`, `TimeSlot`, `Track`, `Speaker`).
- `participation` — attendee actions (`EventRegistration`, `AgendaSelection`).
- `tasks` — staff tasks (`Task`).
- `notifications` — scheduling and channels; the topmost domain, nobody imports it.

Rules:

- Routers contain **no** business logic: only validation, a service call, and a response.
- Services know nothing about `Request`/`Response` and never return ORM models outward.
- Repositories are the only place with SQLAlchemy queries.
- Pydantic schemas are separate from ORM. ORM is never serialized directly.
- `core/` holds only cross-cutting code with no domain logic.
- `db/base.py` defines `Base`; every domain model is imported before Alembic autogenerate.
- If two domains need a shared type, it goes to `core/`, not into one of the domains.

### Service and repository classes

Every service and repository is a class. Module-level business functions are
not allowed.

```python
class EventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_event(self, event_id: UUID) -> Event | None: ...


class EventService:
    def __init__(self, session: AsyncSession) -> None:
        self._repository = EventRepository(session)
        self._organizers = OrganizerService(session)

    async def get_event(self, event_id: UUID, user: UserRead) -> EventSummary: ...
```

- The constructor takes the request `AsyncSession`; every use case is an
  `async` method.
- A service creates and owns its repository. Only the service uses it.
- Routers receive services through `Depends`: `get_event_service(session)` →
  `EventServiceDep`. They never import repositories.
- A cross-domain call instantiates the lower domain's service with the same
  session (`OrganizerService(session)`), never its repository or models.
- Request-scoped infrastructure (`Clock`, `Settings`, `EmailSender`,
  `RateLimiter`) is passed to the method that needs it.
- Pure helpers are `@staticmethod` or private methods. Module-level constants
  are allowed.

### SQLAlchemy 2.0

- Async only: `AsyncSession`, `asyncpg`. No sync sessions.
- Typed models: `Mapped[T]` + `mapped_column(...)`.
- One session per request, one transaction per use case.
  Commit in the FastAPI dependency (`async with session.begin()`), not in every repository.
  The session dependency uses `scope="function"` so the commit happens before the response is sent.
- Lazy loading is forbidden: use explicit `selectinload` / `joinedload`.
- Uniqueness constraints live in the database, not only in code.
  Catch `IntegrityError` and turn it into a domain error (`409 Conflict`).
- Primary keys are UUIDs. Foreign keys are indexed.
- Time is always timezone-aware and stored in UTC. No naive `datetime`.
- Tables and columns are `snake_case`; tables are plural.

### Configuration

- `pydantic-settings`, a single `Settings` class, values only from the environment.
- Secrets never appear in code, logs, or git. There is a `.env.example`.
- Settings are read via a cached `get_settings()`, not scattered across modules.

### Errors

- A hierarchy of custom exceptions (`NotFound`, `Forbidden`, `Conflict`, `Validation`).
- A global exception handler maps them to HTTP. Services do not raise `HTTPException`.
- Public error shape is stable: `{"error": {"code": "...", "message": "..."}}`.
- Internal details and stack traces never reach the client.

### API

- Prefix `/api/v1`. Resources are plural nouns; no verbs in paths.
- HTTP semantics:
  - `GET` — read, `POST` — create, `PATCH` — partial update,
    `PUT` — idempotent create or replace, `DELETE` — remove.
  - A state transition is a `PATCH` on the resource
    (`{"status": "PUBLISHED"}`), never a separate action endpoint.
  - An action that produces a resource is modelled as that resource:
    `POST /auth/verification-codes`, `POST /auth/sessions`.
- Nesting is at most two levels: `/events/{eventId}/registrations`.
- Emails, codes, and session tokens never appear in the path.
- Status codes by meaning: `201` create (+ `Location`), `202` async delivery,
  `204` delete, `400` invalid request, `401` unauthenticated, `403` forbidden,
  `404` missing, `409` conflict, `422` validation, `429` rate limited.
- Pagination: `limit` / `offset`, with an upper bound.
- Lists have a stable sort order.
- Each router gets its own OpenAPI tag.
- Idempotency where repeats matter:
  `PUT /events/{eventId}/registrations/me`,
  `PUT /users/me/agenda-selections/{agendaItemId}`.
- Singleton aliases `me` and `current` are allowed:
  `/users/me`, `/auth/sessions/current`.

### Security

- Sign-in codes: 8 digits, 10-minute TTL, at most 5 attempts, stored as HMAC-SHA256 with a server secret.
- Organizer passwords (when set): `argon2id`.
- Sessions: an opaque token in an `httpOnly; SameSite=Lax; Path=/` cookie (`Secure` except local),
  stored hashed in the DB. 30-day TTL, rotated on sign-in, revoked on logout.
- CSRF: `Origin` check on unsafe methods.
- Rate limiting on code creation and session creation.
- The response to a code request is always identical — no email enumeration.
- Push endpoints and tokens are never logged.

### Authentication API

Cookie sessions only. No JWT: the token is a random opaque string, stored hashed in the DB.
The cookie is `HttpOnly; SameSite=Lax; Path=/`, `Secure` everywhere except `APP_ENV=local`,
with a 30-day TTL.

- `POST /auth/verification-codes` `{email}` → `202`. Always the same response.
- `POST /auth/sessions` `{email, code}` → `201`, sets the cookie.
  With a password (#82): `{email, password}` on the same endpoint.
- `GET /users/me` → the current user.
- `DELETE /auth/sessions/current` → `204`, clears the cookie.
- `DELETE /auth/sessions` → `204`, revokes every session of the user.
- `PUT /users/me/password` `{currentPassword, newPassword}` → `204`.
- `POST /auth/password-reset-codes` `{email}` → `202`.
- `POST /auth/password-resets` `{email, code, newPassword}` → `204`, revokes all sessions.

---

## 5. Frontend rules

- TypeScript `strict: true`. `any` is forbidden; `unknown` + narrowing is fine.
- Function components and hooks. Business logic lives in hooks/services, not in JSX.
- Server state — **TanStack Query** (with `localStorage` persistence for offline viewing). No Redux for server data.
  Local state — `useState` / context, and only when necessary.
- One typed API client in `shared/api`. `fetch` with `credentials: "include"`.
  Errors are normalized to a single type.
- The session lives only in an `httpOnly` cookie. Never store tokens in JS,
  `localStorage`, or `sessionStorage`. Auth state comes from `GET /users/me`.
- Forms — `react-hook-form` + `zod`; schemas are reused.
- Routing — React Router; pages are lazy-loaded.
- Styling — Tailwind. No inline styles.
- Small components with explicit props. Named exports.
- Accessibility: semantic tags, `label`, focus, contrast, tap targets ≥ 44px.
- Mobile first: phone before desktop.

### PWA

- `manifest.json` + icons, `display: standalone`.
- App shell precaching via `vite-plugin-pwa` + `localStorage` TanStack Query cache for read-only offline access.
- Handle `push` and `notificationclick` for Web Push notifications.
- Ask for push permission after a user action, never on the first screen.
- On iOS, push works only for an installed PWA — show a hint.
- Revoke `PushSubscription` on logout.

### i18n and time

- Languages: EN first (dictionary-based in `shared/i18n`, structured to add SK / RU easily). Strings live in dictionaries, not in JSX.
- Dates and times via `Intl`, in the event timezone and the user's local timezone.
- The timezone is detected from the browser, never asked.

---

## 6. Domain: what must not break

- `EventRegistration` — `UNIQUE(event_id, user_id)`. Repeated calls are idempotent.
- `AgendaSelection` — `UNIQUE(user_id, agenda_item_id)`. It is a plan, not a booking.
- `OrganizerMembership` — access to every event of the team.
  `EventStaff` — access to a single event only.
- `Task` — one assignee; statuses `TODO / IN_PROGRESS / BLOCKED / DONE`.
- `ScheduledNotification.dedupeKey` is unique: `{userId}:{agendaItemId}:{type}`.
  Retries must never produce duplicates.
- `EventPerk` is read-only: no claims, stock, or reservations.
  Publicly visible only for `PUBLISHED` events.
- Changing an `AgendaItem` notifies **only** users who have it in their plan.
- Removing a slot from the plan cancels its reminders (`CANCELLED`).

---

## 7. Tests

### Backend — pytest

- `pytest` + `pytest-asyncio` + `httpx.AsyncClient`.
- Integration tests hit a **real PostgreSQL** (a dedicated test database),
  not SQLite and not mocks. Each test runs in a transaction that is rolled back.
- `tests/` mirrors `app/`: `tests/auth/`, `tests/events/`, and so on.
  Flows that span domains live in `tests/integration/`.
- Mock only external systems: email delivery and Web Push (behind interfaces).
- Test data comes from factories (`polyfactory` or our own), never copy-pasted dicts.
- Required coverage before merge:
  - code sign-in: success, expired code, attempt limit, replayed code;
  - event registration: success, duplicate, unauthenticated;
  - personal plan: add, remove, duplicate, another user's slot;
  - notifications: creation, cancellation, `dedupeKey` idempotency;
  - tasks: status change, assignee permissions.
- Every bug fix ships with a regression test.
- Tests must not depend on run order or the current time — time is injected.

### Frontend

- Vitest + React Testing Library for components and hooks.
- E2E (Playwright) only for the critical path, if time allows.

---

## 8. Code quality

### KISS

- The simplest solution that works. No "for the future".
- Small functions, early returns, minimal nesting.
- Explicit over implicit. No magic, no metaprogramming.
- Do not optimize before a problem exists.

### DRY — with judgment

- Rule of three: abstract after the third repetition, not the first.
- Duplication is better than the wrong abstraction.
- Shared utilities only when genuinely shared, not "just in case".

### Patterns — where they fit

- **Repository** — `class XRepository(session)`; the only place with SQLAlchemy queries.
- **Service layer** — `class XService(session)`, owns its repository; business operations and transaction boundaries.
- **Unit of Work** — session/transaction per request.
- **Strategy** — notification channels (push / email).
- **Factory** — test data.
- **DI** — via `Depends`: `get_x_service(session) -> XService`, exposed as `XServiceDep`. No hand-rolled containers.
- **Domain events** — only when real subscribers appear.

Avoid: a god `BaseRepository`, abstraction for its own sake,
premature microservices, CQRS/Event Sourcing in this project.

---

## 9. Commands

### Backend

```bash
cd backend/src
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
uv run pytest
uv run ruff check .
uv run ruff format .
uv run mypy app
```

### Frontend

```bash
cd frontend
bun install
bun run dev
bun run build
bun run test
bun run lint
```

### Infrastructure

```bash
docker compose up -d db mailpit
```

---

## 10. Definition of Done

A task is done when:

- [ ] the code builds and runs;
- [ ] `pytest` is green and new scenarios are covered;
- [ ] `ruff check`, `ruff format --check`, `mypy` pass;
- [ ] `bun run lint`, `bun run build`, `bun run test` pass;
- [ ] an Alembic migration exists if the schema changed;
- [ ] no secrets, debug prints, or dead code;
- [ ] OpenAPI reflects the changes;
- [ ] the UI is checked at mobile width and with a keyboard;
- [ ] the changes match `diag.improved.plantuml`.

---

## 11. Git

- Conventional Commits: `feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`.
- Small commits, one concern per commit.
- Never commit: `.env`, `.venv`, `node_modules`, `__pycache__`, `dist`, caches.
- Migrations are committed together with the model changes.

---

## 12. How an agent should work

1. Read `AGENTS.md` and `diag.improved.plantuml`.
2. Check that the task is in scope for the MVP. If not, say so; do not implement it silently.
3. Do not change the domain model without explicit agreement.
4. Follow the existing domain boundaries and patterns; do not introduce a new style in a single file.
5. Import another domain through its service class, never through its repository or models.
6. Add use cases as `<Domain>Service` methods and queries as `<Domain>Repository` methods; never as module-level functions.
7. Write the test together with the code, not "later".
8. Run the quality gates before finishing.
9. Do not rebuild the diagram PNG.
10. When something is ambiguous, ask instead of guessing.

---

## 13. Multi-agent workflow

The project defines its agent team in `.opencode/agents/`; `lead` is the
default primary agent and `.opencode/opencode.jsonc` selects it.

| Agent | Mode | Responsibility |
|---|---|---|
| `lead` | primary | decompose, delegate, return findings to the owner, commit |
| `backend` | subagent | one backend domain slice with migration and tests |
| `frontend` | subagent | React/TypeScript PWA features |
| `tester` | subagent | independent tests and regression coverage |
| `reviewer` | subagent | read-only review of the diff against this file and the diagram |
| `qa` | subagent | runs every quality gate and reports exact failures |

Flow: explore → `backend` ∥ `frontend` → `tester` → `reviewer` ∥ `qa` →
`lead` commits.

- Only `lead` commits, pushes or reverts. Subagents never touch git history.
- `lead` sends a finding back to the agent that owns the file instead of
  rewriting another agent's layer itself.
- A change is merged only after `qa` is green; findings from `reviewer` are
  fixed or explicitly declined with a reason.
- Each subagent reports: files changed, commands run, results, and anything
  left for another agent. No report means the work is not done.
- The workflow does not relax this file: scope, layering, security and DoD
  rules still apply to every agent.
