# Backend TODO — Missing MVP Endpoints for Frontend Integration

> **Goal:** Minimal, essential backend work needed to switch the frontend from mock data (`USE_MOCK_API = true`) to the real FastAPI backend.
>
> Based on `openapi.json` (45 existing paths), `AGENTS.md`, and `diag.improved.plantuml`.
> All JSON payloads use `camelCase`, UUID primary keys, UTC ISO-8601 timestamps, cookie-based auth, and the standard error shape `{"error": {"code": "...", "message": "..."}}`.

> **Progress:** Attendance, staff roster/presence, profile updates, event/organizer ratings, private attendee questions and replies, and private event expectations are implemented on `feat/complete-roadmap`. Migrations and the PlantUML source are updated; `diag.improved.png` was not rebuilt.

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

**Product flow:** Attendees are checked in when staff scans their QR pass. **Staff check themselves in manually** with 1 tap ("I'm on-site") when arriving at the venue (and leads can also toggle any staff member manually).

**What is missing from `openapi.json`** (`EventStaff` exists in `diag.improved.plantuml`, but has no endpoints yet):

1. **List event staff (with on-site check-in status)**
   - `GET /api/v1/events/{event_id}/staff`
   - **Auth:** Organizer member or `EventStaff` for this event.
   - **Response (`200 OK`):**
     ```json
     {
       "items": [
         {
           "id": "uuid",
           "eventId": "uuid",
           "userId": "uuid",
           "name": "Lea S.",
           "email": "lea.s@telekom.com",
           "roleLabel": "Staff · Catering",
           "checkedInAt": null
         }
       ],
       "total": 5,
       "checkedInCount": 4
     }
     ```
   - *Model note:* Add nullable `checked_in_at: timestamptz` (and optional `role_label: str`) to `event_staff` (update `diag.improved.plantuml` + Alembic migration).

2. **Manual 1-tap self check-in / check-out for arriving staff**
   - `PUT /api/v1/events/{event_id}/staff/me/check-in`
     - **Auth:** Current user must be `EventStaff` or `OrganizerMembership` of this event.
     - **Behavior:** Idempotently sets `checkedInAt = now(UTC)` for the current user on this event.
     - **Response (`200 OK`):** Updated staff record (`{ id, userId, name, email, roleLabel, checkedInAt }`).
   - `DELETE /api/v1/events/{event_id}/staff/me/check-in`
     - **Behavior:** Clears `checkedInAt = null` ("Leave site").
     - **Response:** `204 No Content`.

3. **Assign / remove single-event staff & lead manual toggle**
   - `POST /api/v1/events/{event_id}/staff` — body `{ "email": "staff@telekom.com", "roleLabel": "Check-in Desk" }` → `201 Created`.
   - `DELETE /api/v1/events/{event_id}/staff/{user_id}` → `204 No Content`.
   - `PATCH /api/v1/events/{event_id}/staff/{user_id}` — body `{ "checkedIn": true | false, "roleLabel"?: string }` → `200 OK` (allows an organizer lead to mark another staff member present/absent manually).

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

### 2.1 Event Updates Feed & Organizer Broadcasts

**What already exists:** Push subscription CRUD (`/api/v1/users/me/push-subscriptions`) and `/api/v1/dev/push-notifications`.
**What is missing:** Real attendee updates feed and organizer "Send update" broadcast screen.

1. **List event updates (attendee & organizer feed)**
   - `GET /api/v1/events/{event_id}/notifications?limit=50&offset=0`
   - **Auth:** Public for `PUBLISHED` events (or registered attendees + staff).
   - **Response (`200 OK`):**
     ```json
     {
       "items": [
         {
           "id": "uuid",
           "eventId": "uuid",
           "channel": "ANNOUNCEMENT",
           "title": "Schedule update",
           "body": "Edge AI workshop moved to Lab 3 at 10:30.",
           "sentAt": "2026-11-28T10:12:00Z"
         }
       ],
       "total": 3
     }
     ```

2. **Organizer broadcast announcement**
   - `POST /api/v1/events/{event_id}/notifications`
   - **Auth:** Organizer member or `EventStaff` for this event.
   - **Request body:**
     ```json
     {
       "audience": "ALL_REGISTERED",
       "channel": "ANNOUNCEMENT",
       "body": "Keynote starts in 10 minutes in Hall A.",
       "sendEmail": true,
       "sendWebPush": true
     }
     ```
     (`audience`: `"ALL_REGISTERED" | "SESSION_PLANS"`)
   - **Response (`202 Accepted`):** Created broadcast record + queued delivery count (`{ id, sentAt, recipientCount }`).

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

- **Agenda builder lookup CRUD:** `POST /api/v1/events/{event_id}/tracks`, `POST /api/v1/venues/{venue_id}/rooms`, `POST /api/v1/speakers` (right now `openapi.json` has `TrackRead`, `RoomRead`, `SpeakerRead` on `PublicEventDetail`, plus session speaker assignment, but no create endpoints for tracks/rooms/speakers).
- **Event attendance counters on `EventSummary` / `PublicEventDetail`:** Include `registeredCount` and `checkedInCount` (for organizer views) so the organizer overview doesn't require an extra call.

---

## 4. Integration Checklist (When Switching Frontend Off Mocks)

- Frontend mock switch lives in `frontend/src/shared/api/config.ts` (`USE_MOCK_API`).
- The API base URL is `VITE_API_URL` (default `/api/v1`); authenticated requests use `credentials: "include"`.
- In live mode, notes and folders remain in browser `localStorage`; attendance, questions, and personal expectations use their live endpoints. Do not present other writes as successful until their corresponding backend endpoints exist.
- Ensure CORS (`allow_credentials=True`) and `CSRF Origin` allow the frontend dev/demo origin (`http://localhost:5173` and the demo HTTPS domain).
