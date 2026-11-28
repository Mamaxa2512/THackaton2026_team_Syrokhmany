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
