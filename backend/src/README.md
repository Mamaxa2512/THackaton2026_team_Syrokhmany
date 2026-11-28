# Organizer teams and invitations

Apply migrations with `uv run alembic upgrade head` before using the team API.
All routes below use the `/api/v1` prefix and require an active cookie session.

- `POST /organizers` creates a team and assigns its creator as `OWNER`.
- `GET /users/me/organizers` lists the current user's active memberships' teams.
- `GET /organizers/{id}` and `GET /organizers/{id}/members` require active membership.
- `PATCH /organizers/{id}/members/{userId}` changes a role; `DELETE` removes membership.
- `POST /organizers/{id}/invitations` accepts `{email, role}` and sends an email from the team.
- `GET /organizers/{id}/invitations` lists invitation metadata without tokens or hashes.
- `PATCH /invitations/{id}` accepts `{status: "ACCEPTED", token}`.

List endpoints support `limit` (1–100, default 20) and `offset` (default 0).
Owners manage all roles; admins manage managers and members. Members and managers
can read the team but cannot manage membership. The final active owner cannot be
removed or demoted. Suspended teams cannot be accessed or joined.

Invitation secrets are random, stored only as SHA-256 hashes, and expire after
`ORGANIZER_INVITATION_TTL_HOURS` (default 72). A new invitation invalidates earlier
unused invitations for that recipient and team. Removal also invalidates them.
Acceptance requires the invited user's active session and is single-use.

The email URL is `${APP_URL}/invitations/{id}#token=...`: its fragment keeps the
secret out of HTTP access logs and Referer headers. The frontend acceptance page
is part of #91 and is not implemented here. It must retain the fragment through
email-code sign-in, send the token in the PATCH body, then clear it from the URL.
Team-owned event creation and listing are implemented separately in #86.

# Email digest and calendars

Registration (`PUT /events/{eventId}/registrations/me`) immediately sends a
localized confirmation (EN/SK/RU) with the event `.ics` attachment. Repeated
calls are idempotent and do not resend the email.

`GET /events/{slug}/calendar.ics` returns the public event. The authenticated
`GET /users/me/agenda-selections/calendar.ics?eventId=...` returns exactly the
slots in the personal plan. Calendar timestamps are UTC.

The event-day digest is a job, not a request-time action:

```bash
uv run python -m app.notifications --date 2026-05-01
```

It creates one `PLAN_DIGEST` per attendee, event and event-local day, deduped by
`{userId}:{eventId}:PLAN_DIGEST:{day}`, and sends only the slots selected for
that day. `--now` accepts an ISO timestamp for deterministic runs. SMTP uses
`SMTP_HOST`, `SMTP_PORT` and `SMTP_FROM` (Mailpit by default in local development).

# Direct calendar integration

Set the provider credentials from `.env.example` to enable a provider. A provider
without credentials is reported as unavailable; the other provider keeps working.

- `POST /users/me/calendar-connections` `{provider}` returns an authorization URL.
- `GET /users/me/calendar-connections` returns account, status and last sync time.
- `PATCH /users/me/calendar-connections/{id}` `{syncEnabled}` pauses or resumes sync.
- `DELETE /users/me/calendar-connections/{id}` revokes the token and stops sync.
  Add `?deleteCalendar=true` to also delete the app-created calendar.
- `GET /calendar-connections/callback/{provider}` completes the OAuth flow and
  redirects to `${APP_URL}/profile?calendar=connected|error`.
- `POST /users/me/calendar-syncs` `{connectionId}` queues an on-demand reconcile.

Access and refresh tokens are encrypted with `CALENDAR_TOKEN_ENCRYPTION_KEY`
(Fernet). Outside `APP_ENV=local` the key is required; locally an empty key is
derived from `SESSION_SECRET`. Sync is one-way into a dedicated calendar named
`Event Experience — My Plan`; the primary calendar is never written.

Run the reconcile worker from cron every 15 minutes:

```bash
cd backend/src && uv run python -m app.calendars --reconcile
```

A job is claimed with `FOR UPDATE SKIP LOCKED`. Retryable provider errors use
exponential backoff, invalid grants move the connection to `REAUTH_REQUIRED`, and
an event deleted in the external calendar is marked `MISSING_EXTERNALLY` and is
never recreated automatically. Google revokes the OAuth grant on disconnect;
Microsoft Graph has no per-token revoke endpoint, so its tokens are cleared
locally and the user can also remove the app in their Microsoft account.

