# One image for the API and the worker, so they can never run different code.
FROM python:3.12-slim-trixie
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev
COPY . .
RUN useradd --uid 10001 --no-create-home brains
USER brains
# Longer than the site keeps a connection, or it would ask on one that is just closing.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", \
  "--timeout-keep-alive", "75"]
