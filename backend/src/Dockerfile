# ---- builder: compile dependencies into a virtualenv ----
FROM python:3.14-slim AS builder

# Install the latest standalone uv binary (no extra Python tooling needed).
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /build

# Copy only the dependency manifests first so Docker layer caching
# skips reinstalling dependencies when only the source changes.
COPY pyproject.toml uv.lock ./

# Frozen install from uv.lock straight to the final venv location,
# dev dependencies included (dev image).
RUN uv sync --frozen --no-install-project

# ---- runtime: slim image with only the prepared venv and the source ----
FROM python:3.14-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

# Run as a dedicated non-root user.
RUN groupadd --system app && useradd --system --gid app --home /app app

# Bring over the ready virtualenv (created at /app/.venv in the builder).
COPY --from=builder /app/.venv /app/.venv
# Rebase bin shebangs from the builder layout to the runtime layout.
RUN find /app/.venv/bin -maxdepth 1 -type f -exec sed -i 's|/build/.venv|/app/.venv|g' {} +

# Application source; ownership matches the runtime user.
COPY --chown=app:app . /app/

WORKDIR /app

USER app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
