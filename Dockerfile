# UI stage (M3, #15): the Next.js static export is built with Node, then
# only its out/ files enter the final image - no Node runtime in it, per
# the slim-image discipline (ADR 0003, NAS disk at 85%).
FROM node:22-slim AS ui
WORKDIR /build
COPY ui/package.json ui/package-lock.json ./
# --legacy-peer-deps: the vite@^8 / vitest@^5 pair is what the project
# runs and tests against locally; the flag documents that tested reality.
RUN npm ci --no-audit --no-fund --legacy-peer-deps
COPY ui .
RUN npm run build

FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Dependencies first for better layer caching (slim image discipline, ADR 0003).
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .
RUN uv sync --frozen --no-dev

# The UI export (ADR 0003): served by FastAPI when STATIC_DIR is set.
COPY --from=ui /build/out /app/static

ENV PATH="/app/.venv/bin:$PATH" \
    STATIC_DIR=/app/static

EXPOSE 8000

CMD ["python", "-m", "agentjardinier"]
