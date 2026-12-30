# One image for the API, both workers, the migrations and the clock, so that they can never run
# different code. Build it from the top folder: docker build --file api/Dockerfile .
FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS base

FROM base AS packages
COPY --from=ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY api/pyproject.toml api/uv.lock api/.python-version ./
RUN uv sync --locked --no-dev

FROM base
# psycopg brings its own OpenSSL, which would not find the system's certificates by itself.
# Live unless someone says otherwise, so that a forgotten setting stops it instead of loosening it.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH="/app/.venv/bin:$PATH" \
    BRAINS_ENVIRONMENT=production \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
WORKDIR /app
RUN useradd --uid 10001 --no-create-home brains
COPY --from=packages /app/.venv .venv
COPY api .
USER brains
EXPOSE 8000
# Longer than the site keeps a connection, or it would ask on one that is just closing.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", \
  "--timeout-keep-alive", "75"]
