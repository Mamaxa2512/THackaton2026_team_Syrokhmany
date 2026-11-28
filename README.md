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

One origin serves the built PWA and proxies `/api/*` and `/health` to the `api` container:

```bash
cp .env.example .env
docker compose up -d --build db mailpit api web
docker compose ps
```

Open http://localhost:8080 (set `WEB_PORT` in `.env` to use another port).

Open the web origin as `http://localhost:${WEB_PORT}` exactly: using `127.0.0.1` or a
LAN IP makes unsafe requests fail the backend `Origin` check (`403`), because compose
sets `APP_URL` to the `localhost` origin.

The frontend image is built with `VITE_API_URL=/api/v1`, so the browser calls the same
origin and Caddy forwards it to `api:8000`. Compose also overrides the backend `APP_URL`
to the web origin so `OriginCheckMiddleware` accepts the requests.

Smoke checks:

```bash
curl -i http://localhost:8080/health
curl -i http://localhost:8080/events/some-slug   # SPA shell (index.html)
curl -i http://localhost:8080/api/v1/events      # backend API
```

## Local development

Start Postgres and Mailpit first (`docker compose up -d db mailpit`).

Backend, from `backend/src`:

```bash
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Frontend, from `frontend`:

```bash
bun install
bun run dev
```

Local `bun run dev` talks to `http://localhost:8000/api/v1`; the Docker image uses the
same-origin `/api/v1` path instead.
