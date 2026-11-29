# THackaton2026_team_Syrokhmany

## Database

PostgreSQL schema for the domain model in [diag.improved.plantuml](./diag.improved.plantuml),
in [db/](./db). A project-local PostgreSQL 18 cluster runs on port 5433 — no admin
rights needed and no conflict with any other install:

```powershell
.\db\scripts\pg.ps1 start     # start the cluster
.\db\scripts\pg.ps1 psql      # open a shell
.\db\scripts\pg.ps1 test      # run the schema self-tests
```

Connection: `localhost:5433`, database `eventsys`, user `eventsys`.
See [db/README.md](./db/README.md) for setup, VS Code details and schema decisions.

## Local infrastructure (Docker)

Postgres 16 and Mailpit run in containers — nothing is installed on the host.
Copy `.env.example` to `.env` and adjust if needed (`.env` is gitignored):

```bash
cp .env.example .env
docker compose up -d db mailpit
docker compose ps          # both services should report healthy
```

| Service | Container port | Host port (default) | Purpose |
|---|---|---|---|
| `db` | 5432 | `POSTGRES_PORT` (5433) | PostgreSQL 16, data in named volume `pgdata` |
| `mailpit` | 1025 / 8025 | `SMTP_PORT` / `MAILPIT_UI_PORT` | Dev SMTP + web UI at http://localhost:8025 |

Backend app config (used by `api` in [#75](https://github.com/Mamaxa2512/THackaton2026_team_Syrokhmany/issues/75)):

```env
DATABASE_URL=postgresql+asyncpg://eventsys:eventsys@db:5432/eventsys
SMTP_HOST=mailpit
SMTP_PORT=1025
```

> Note: if host port 5433 is already taken (for example by the `db/scripts/pg.ps1` cluster),
> set `POSTGRES_PORT=5434` in `.env` and run `docker compose up -d --remove-orphans`.

## Full stack with Docker

One origin serves the built PWA and proxies `/api/*` and `/health` to the `api` container.
Prerequisites: Docker with Compose v2.

```bash
cp .env.example .env        # once; adjust ports/secrets if needed
docker compose up --build   # add -d to run in the background
docker compose ps           # db + api healthy; mailpit, web and both workers running
```

Open http://localhost:8080. Set `WEB_PORT` in `.env` to publish another port, for example
`WEB_PORT=8180 docker compose up --build`. The other published ports can be changed the
same way: `POSTGRES_PORT`, `API_PORT`, `SMTP_PORT`, `MAILPIT_UI_PORT`.

The `api` port is published on loopback only (`127.0.0.1:${API_PORT:-8000}`), so only Caddy
on the compose network and local processes on the host can reach it; local processes are
trusted in this dev setup. That binding is why uvicorn runs with `--forwarded-allow-ips='*'`:
a local process could spoof `X-Forwarded-For`, but Caddy overwrites it for external traffic.
For direct local API access use `http://127.0.0.1:${API_PORT:-8000}`, not `localhost`, because
the binding is IPv4-only.

The `api` container runs `alembic upgrade head` before starting uvicorn, so a fresh
`pgdata` volume is migrated automatically on the first start. Only `./backend/src/app`
is bind-mounted, not `alembic/`, so after adding or changing migration files rebuild the
image and recreate the container — it applies them on start:

```bash
docker compose build api
docker compose up -d api
```

Dependency or lockfile changes also need `docker compose build api` followed by
`docker compose up -d`: the runtime virtualenv ships inside the image, with no volume
shadowing it.

Open the web origin as `http://localhost:${WEB_PORT}` exactly: using `127.0.0.1` or a
LAN IP makes unsafe requests fail the backend `Origin` check (`403`), because compose
sets `APP_URL` to the `localhost` origin.

The frontend image is built with `VITE_API_URL=/api/v1`, so the browser calls the same
origin and Caddy forwards it to `api:8000`. Compose also overrides the backend `APP_URL`
to the web origin so `OriginCheckMiddleware` accepts the requests.

Mailpit captures sign-in emails at http://localhost:8025 (or `${MAILPIT_UI_PORT}`).
This build has no sign-in screen; request a code directly, then open Mailpit to read it:

```bash
curl -sS -X POST http://localhost:${WEB_PORT:-8080}/api/v1/auth/verification-codes \
  -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.com"}'
```

Smoke checks:

```bash
curl -i http://localhost:8080/health
curl -i http://localhost:8080/events/some-slug   # SPA shell (index.html)
curl -i http://localhost:8080/api/v1/events      # backend API (200 after migrations)
```

`docker compose up` is safe to repeat: existing containers are reused. Stop the stack with
`docker compose down` — the `pgdata` named volume (database) is kept. Pass `-v` only for a
clean database: `docker compose down -v`.

## Local development

Start Postgres and Mailpit first (`docker compose up -d db mailpit`).

Backend, from `backend/src`:

```bash
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

After queueing test email, push, digest, reminder, or organizer broadcast
deliveries, run the one-shot notification worker (from `backend/src`):

```bash
uv run python -m app.notifications
```

### Demo data

After applying migrations, seed a deterministic demo dataset. The commands below
require `.env` (run `cp .env.example .env` once) so `SESSION_SECRET` is set:

```bash
cp .env.example .env        # once, from the repository root
cd backend/src
uv run alembic upgrade head
uv run python -m app.seed
```

The command is local-only and idempotent: it inserts missing demo rows, repairs
legacy reserved demo email addresses, refreshes the live demo event's time window,
and does not clear the database or overwrite attendance, feedback, or task progress.

> **Warning:** the seed creates a known admin credential
> (`admin@example.com` / `Demo1234!`). Use it only against a local
> development database.

Run it only against a local/demo database. It never deletes existing rows. If a
demo email or event slug already belongs to a different record, the unique
constraint will stop the seed; resolve that conflict deliberately rather than
resetting a database that contains data you need.

| Email | Name | Role |
|---|---|---|
| `admin@example.com` | Ada Admin | Global admin, organizer owner |
| `lead@example.com` | Lea Lead | Organizer manager |
| `staff@example.com` | Sam Staff | Organizer member |
| `attendee@example.com` | Alex Attendee | Attendee with a live-event pass awaiting check-in |
| `attendee2@example.com` | Jamie Chen | Attendee with a checked-in live-event pass and past-event feedback |
| `volunteer@example.com` | Morgan Volunteer | Event-only volunteer for the live demo; assigned a task |

All six records have the local-dev password `Demo1234!`; password mode in the
app is intended for organizers. Attendees can sign in with an email code; read
the code from Mailpit at `http://localhost:8025` on the development computer
and enter it on the phone. Use only a trusted local network for these demo
credentials.

Seeded events:

- `telekom-tech-summit-2027` — published conference with agenda, speakers, perks,
  attendee plans and organizer tasks.
- `telekom-ai-lab-live-demo` — a live event positioned around the seed run time,
  with event-only volunteer access, registrations, one unscanned attendee pass,
  announcements and assignable tasks.
- `telekom-innovation-day-demo` — a past event with checked-in attendees,
  feedback and organizer Q&A.
- `telekom-cloud-workshop-2027` — private draft workshop.

For the QR check-in scenario, sign in as `staff@example.com` or
`lead@example.com`, open the live event's attendance screen, then scan the
unscanned pass belonging to `attendee@example.com`. The event-only volunteer
can access assigned tasks, but is deliberately not allowed to view attendee
registrations.

Frontend, from `frontend`:

```bash
bun install
bun run dev
```

Local `bun run dev` talks to `http://localhost:8000/api/v1`; the Docker image uses the
same-origin `/api/v1` path instead.

### Web Push on phones

Web Push needs a VAPID public/private key pair. Put the public and private keys
in the root `.env` as `VAPID_PUBLIC_KEY` and `VAPID_PRIVATE_KEY`; keep the
private key server-side and never add it to frontend configuration. For local
Vite development, create `frontend/.env.local` with the same public key:

```dotenv
VITE_VAPID_PUBLIC_KEY=<your VAPID public key>
```

Restart Vite after changing the key. Docker Compose passes the public key to the
web build from the root `.env`; rebuild the web service after changing it:

```bash
docker compose up -d --build web
```

On the phone, use the HTTPS LAN setup below, install DT Events to the Home
Screen, open the installed PWA, then enable **Push notifications on this
device** from the profile. iOS/iPadOS requires version 16.4 or newer and an
installed PWA. The browser asks for permission only after tapping the enable
button. Local Vite development also needs the notification worker running
(`uv run python -m app.notifications` from `backend/src`); Compose starts its
notification worker automatically.

### Test on phones over the local network

For ordinary UI testing, use the computer's LAN IP (find it with `ip addr` on
Linux, `ipconfig getifaddr en0` on macOS, or `ipconfig` on Windows). Keep all
devices on the same trusted Wi-Fi and allow inbound TCP port `5173` in the
computer's firewall. Replace `192.168.1.50` below with the computer's LAN IP.
For a LAN session using the Compose API, allow that exact frontend origin and
start the API services:

```bash
API_APP_URL=http://192.168.1.50:5173 docker compose up -d db mailpit api
```

Start Vite from `frontend`:

```bash
bun run dev --host 0.0.0.0
```

Open `http://192.168.1.50:5173` on each phone.

To scan QR codes with the live camera, browsers require a secure context. Use a
locally trusted certificate rather than accepting a certificate warning:

1. Install [mkcert](https://github.com/FiloSottile/mkcert) on the development
   computer and run `mkcert -install`.
2. From `frontend`, create a local certificate outside the repository:

   ```bash
   CERT_DIR="$HOME/.local/share/dt-events-certs"
   mkdir -p "$CERT_DIR"
   mkcert -cert-file "$CERT_DIR/lan.pem" -key-file "$CERT_DIR/lan-key.pem" 192.168.1.50 localhost 127.0.0.1
   ```

3. Configure the backend origin for HTTPS and start the API and Vite:

   ```bash
   API_APP_URL=https://192.168.1.50:5173 docker compose up -d db mailpit api
   ```

   From `frontend`, in another terminal:

   ```bash
   VITE_SSL_CERT="$HOME/.local/share/dt-events-certs/lan.pem" \
     VITE_SSL_KEY="$HOME/.local/share/dt-events-certs/lan-key.pem" bun run dev:https
   ```

4. Install and trust the mkcert **root certificate** on each phone, then open
   `https://192.168.1.50:5173`. Find the root certificate directory with
   `mkcert -CAROOT`; transfer only `rootCA.pem` through a trusted channel. Never
   copy or share `rootCA-key.pem`.

   On iPhone, after installing the root certificate profile, enable it under
   **Settings → General → About → Certificate Trust Settings**. On Android,
   install the root certificate as a CA certificate.

The app's `/api` requests are proxied by Vite to the API container through the
computer's loopback port, so phones do not need direct access to port `8000`.
Keep the demo on a trusted network: the seeded accounts share a known password.
If you only need to
test the flow without camera access, use the HTTP URL and the scanner's photo
or manual-code fallback.
