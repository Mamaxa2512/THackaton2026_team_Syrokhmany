# ---- build: compile the PWA with bun ----
FROM oven/bun:1-alpine AS build

WORKDIR /app

# Dependency manifests first so Docker can cache the install layer.
COPY package.json bun.lock ./

# Dev dependencies are required by `tsc -b`; do not install production-only.
RUN bun install --frozen-lockfile

COPY . .

ARG VITE_API_URL=/api/v1
ENV VITE_API_URL=$VITE_API_URL

RUN bun run build

# ---- runtime: Caddy serves the built app and proxies the API ----
FROM caddy:2-alpine AS runtime

COPY --from=build /app/dist /srv
COPY Caddyfile /etc/caddy/Caddyfile

EXPOSE 80
