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

The command is idempotent: it inserts missing rows, repairs legacy reserved
demo email addresses, and does not duplicate seeded data.

> **Warning:** the seed creates a known admin credential
> (`admin@example.com` / `Demo1234!`). Use it only against a local
> development database.

The seed expects a migrated, seed-managed database: if `admin@example.com`
or the demo event slugs already exist with different IDs, start from a clean
database.

| Email | Name | Role |
|---|---|---|
| `admin@example.com` | Ada Admin | Global admin, organizer owner |
| `lead@example.com` | Lea Lead | Organizer manager |
| `staff@example.com` | Sam Staff | Organizer member |
| `attendee@example.com` | Alex Attendee | Attendee, no organizer membership |

All four accounts use the password `Demo1234!`.

Seeded events: `telekom-tech-summit-2027` (published, public conference with
agenda, speakers, perks and tasks) and `telekom-cloud-workshop-2027` (draft,
private workshop).

Frontend, from `frontend`:

```bash
bun install
bun run dev
```

Local `bun run dev` talks to `http://localhost:8000/api/v1`; the Docker image uses the
same-origin `/api/v1` path instead.

To test camera scanning from a phone on the same trusted network, run `bun run dev:https`
and open the HTTPS network URL printed by Vite. The development certificate may need to
be accepted by the phone's browser. Use a trusted HTTPS tunnel if the device does not
accept the local certificate.
