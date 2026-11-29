# Backend TODO — Missing MVP Endpoints for Frontend Integration

> **Goal:** Minimal, essential backend work needed to switch the frontend from mock data (`USE_MOCK_API = true`) to the real FastAPI backend.
>
> Based on `openapi.json` (45 existing paths), `AGENTS.md`, and `diag.improved.plantuml`.
> All JSON payloads use `camelCase`, UUID primary keys, UTC ISO-8601 timestamps, cookie-based auth, and the standard error shape `{"error": {"code": "...", "message": "..."}}`.

> **Progress:** Attendance, staff roster/presence, profile updates, event/organizer ratings, private attendee questions and replies, private event expectations, and event updates/broadcasts are implemented on `feat/complete-roadmap`. Migrations and the PlantUML source are updated; `diag.improved.png` was not rebuilt.

---

## 0. Out of Scope for Backend (Stays in Frontend `localStorage` for MVP)

Do **not** spend backend time on these for the hackathon MVP — the frontend already persists them in `localStorage`:

- **Personal Notes & Folders** (create, edit, delete, drag-to-reorder folders & notes).
- **Offline read-only schedule cache** (TanStack Query persistence in `localStorage`).
- **UI preferences** (PWA install banner dismissal, active filter tabs).

---

## 1. P0 — Must-Have for MVP Demo

### 1.1 Attendee QR Pass & Check-in (Attendance) — Implemented

**What already exists in `openapi.json`:**
- `GET /api/v1/events/{event_id}/registrations` (`RegistrationAttendeeList` — already returns `checkedInAt`!)
- `GET /api/v1/users/me/registrations` (`MyRegistrationRead` — already returns `checkedInAt`)
- `PUT /api/v1/events/{event_id}/registrations/me` (`RegistrationRead` — already returns `checkedInAt`)

**What is missing:**
1. **Include a scannable pass code + attendee email in registration responses**
   - Add `passCode: string` (unique per registration, e.g. short opaque/HMAC token or formatted code derived from `registrationId`, or accept `registrationId` directly) to:
     - `RegistrationRead`
     - `MyRegistrationRead`
     - `RegistrationAttendeeRead` (also add `email: string` for check-in desk search)
   - Add `checkedInCount: int` to `RegistrationAttendeeList` (alongside existing `total`).
   - QR code on the attendee's phone encodes:
     `{FRONTEND_ORIGIN}/organizer/events/{slug}/attendance?scan={passCode}`
     The frontend parses `passCode` from either the URL `?scan=` param or a raw code.

2. **Check in an attendee via QR scan or registration ID**
   - `POST /api/v1/events/{event_id}/check-in`
   - **Auth:** Organizer member (`OrganizerMembership`) or `EventStaff` for this event (`403` otherwise).
   - **Request body** (at least one field required):
     ```json
     {
       "passCode": "DT-DEV-1003",
       "registrationId": "optional-uuid-for-manual-row-check-in"
     }
     ```
   - **Behavior:**
     - Looks up `EventRegistration` belonging to `event_id` by `passCode` or `registrationId` (`404` if not found or belongs to another event).
     - **Idempotent:** If `checkedInAt` is already set, do **not** overwrite it; return `200 OK` with `"alreadyCheckedIn": true`.
     - If not yet checked in, set `checkedInAt = now(UTC)`, `status = "ATTENDED"`, and return `200 OK` with `"alreadyCheckedIn": false`.
   - **Response (`200 OK`):**
     ```json
     {
       "registrationId": "uuid",
       "userId": "uuid",
       "name": "Jonas Lindner",
       "email": "jonas.lindner@siemens.de",
       "passCode": "DT-DEV-1003",
       "status": "ATTENDED",
       "checkedInAt": "2026-11-28T09:12:00Z",
       "alreadyCheckedIn": false
     }
     ```

3. **Undo attendee check-in (mistake correction)**
   - `DELETE /api/v1/events/{event_id}/registrations/{registration_id}/check-in`
   - **Auth:** Organizer member or `EventStaff` for this event.
   - **Behavior:** Clears `checkedInAt = null` and restores `status = "CONFIRMED"`.
   - **Response:** `204 No Content`.

---

### 1.2 Event Staff Roster & Manual Staff Check-in — Implemented

The backend endpoints and event-scoped permissions are implemented. The organizer
Settings page now lists staff and lets managers add a person by email with an
event role and optional role label.

- `GET /api/v1/events/{event_id}/staff` — paginated roster and check-in status.
- `POST /api/v1/events/{event_id}/staff` — assign staff by email, role, and optional role label.
- `DELETE /api/v1/events/{event_id}/staff/{user_id}` — remove an event-specific assignment.
- `PATCH /api/v1/events/{event_id}/staff/{user_id}` — update presence and optional role label.
- `PUT` / `DELETE /api/v1/events/{event_id}/staff/me/check-in` — self check-in/out.

Adding an event staff member grants access only to that event and does not send
an email notification. Organizer-team invitations remain a separate flow that
grants access to all events owned by that team.

---

### 1.3 User Profile Update (`PATCH /api/v1/users/me`) — Implemented

**What already exists:** `GET /api/v1/users/me` (`UserRead`).
**What is missing:** Ability for users to edit their display name, language, timezone, and global notification toggle.

- `PATCH /api/v1/users/me`
- **Auth:** Authenticated user.
- **Request body (all fields optional):**
  ```json
  {
    "name": "Alex Müller",
    "locale": "EN",
    "timezone": "Europe/Berlin",
    "notificationsEnabled": true
  }
  ```
- **Response (`200 OK`):** `UserRead`.
- *(Optional nice-to-have fields on `User`: `company`, `nickname`, `contacts` — if skipped, frontend keeps them optional/local.)*

---

## 2. P1 — Needed for Complete End-to-End Flow

### 2.1 Event Updates Feed & Organizer Broadcasts — Implemented

- `GET /api/v1/events/{event_id}/notifications?limit=50&offset=0` — public, stable paginated feed for published events.
- `POST /api/v1/events/{event_id}/notifications` — organizers and assigned event staff can publish an announcement to `ALL_REGISTERED` or `SESSION_PLANS`; email and Web Push channels are independently selectable.
- `GET` / `PATCH /api/v1/events/{event_id}/notification-preferences` — per-user schedule-change, reminder, announcement and partner-offer preferences.
- The response is `202 Accepted` and includes `recipientCount`. Eligible deliveries are persisted and processed by the one-shot `uv run python -m app.notifications` worker; schedule it periodically or run it after a broadcast. It also processes digests and plan notifications.
- `SESSION_PLANS` targets active registered attendees with at least one selected public agenda item. Global notification opt-outs and per-event announcement preferences are respected. Push requires an active subscription.

---

### 2.2 Post-Event Feedback — Implemented

The Home screen displays a **"Share feedback"** CTA for ended events where the user was a registered attendee.

1. **Submit feedback (idempotent per user & event)**
   - `PUT /api/v1/events/{event_id}/feedback/me`
   - **Auth:** Authenticated user registered for `event_id` (only after event `endAt` or while `ended`).
   - **Request body:**
     ```json
     {
       "overallRating": 5,
       "organizerRating": 5,
       "venueRating": "GOOD",
       "sessionRatings": { "agenda-item-uuid": 5 },
       "comment": "Great workshops and smooth QR check-in!"
     }
     ```
   - **Response (`200 OK`):** Saved feedback object.
   - Also expose `feedbackSubmitted: boolean` on `MyRegistrationRead` (or `GET /api/v1/events/{event_id}/feedback/me` returning `200` / `404`).
   - The implementation exposes the attendee's own feedback, includes event and organizer ratings, returns public rating aggregates without comments, and restricts written feedback to event managers.
   - `GET /api/v1/events/{event_id}/feedback/summary` exposes rating aggregates publicly; `GET /api/v1/events/{event_id}/feedback` exposes written comments only to event managers.

   ### 2.3 Private Attendee Questions — Implemented

   - `POST /api/v1/events/{event_id}/questions` — registered attendees submit a question.
   - `GET /api/v1/events/{event_id}/questions/me` — attendees list only their own questions and replies.
   - `GET /api/v1/events/{event_id}/questions` — event managers list questions and asker names.
   - `PATCH /api/v1/events/{event_id}/questions/{question_id}` — event managers answer or update a reply.
   - Questions and replies remain private to the attendee and organizer team; this is not a public Q&A or chat.

   ### 2.4 Private Event Expectations — Implemented

   - `GET /api/v1/events/{event_id}/expectations/me` — read the current attendee's expectation.
   - `PUT /api/v1/events/{event_id}/expectations/me` — create or replace the current attendee's expectation.
   - Each attendee has one private expectation per published event. Other attendees and organizers cannot read it.

---

## 3. P2 — Optional (If Time Permits Before Demo)

- **Agenda builder lookup CRUD:** `POST /api/v1/events/{event_id}/tracks` and `POST /api/v1/venues/{venue_id}/rooms` are still missing; `openapi.json` exposes `TrackRead`/`RoomRead` on `PublicEventDetail` without create endpoints. Speakers are done: `GET/POST /api/v1/speakers` plus `GET/PATCH/DELETE /api/v1/speakers/{speaker_id}` manage the global speaker library, `PUT/DELETE /api/v1/sessions/{session_id}/speakers/{speaker_id}` assign an existing speaker, and `POST /api/v1/sessions/{session_id}/speakers` finds or creates a speaker by email and assigns them.
- **Event attendance counters on `EventSummary` / `PublicEventDetail`:** Include `registeredCount` and `checkedInCount` (for organizer views) so the organizer overview doesn't require an extra call.

---

## 4. Integration Checklist (When Switching Frontend Off Mocks)

- Frontend mock switch lives in `frontend/src/shared/api/config.ts` (`USE_MOCK_API`).
- The API base URL is `VITE_API_URL` (default `/api/v1`); authenticated requests use `credentials: "include"`.
- In live mode, notes and folders remain in browser `localStorage`; attendance, questions, expectations, event updates and notification preferences use their live endpoints. Broadcast email/Web Push deliveries remain queued until the notification worker runs.
- Ensure CORS (`allow_credentials=True`) and `CSRF Origin` allow the frontend dev/demo origin (`http://localhost:5173` and the demo HTTPS domain).
