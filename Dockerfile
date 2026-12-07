FROM node:24.14.0-bookworm-slim AS frontend
WORKDIR /app/web
COPY web/package*.json ./
RUN --mount=type=secret,id=proxy_ca \
    if [ -f /run/secrets/proxy_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/proxy_ca; fi && npm ci
COPY web/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.10.9 AS uv
FROM python:3.12.13-slim-bookworm
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=proxy_ca \
    if [ -f /run/secrets/proxy_ca ]; then export SSL_CERT_FILE=/run/secrets/proxy_ca; fi && \
    uv sync --locked --no-dev && useradd --system --uid 10001 app && mkdir var && chown app var
COPY --chown=app:app claimtrace/ claimtrace/
COPY --from=frontend /app/web/dist web/dist
USER app
EXPOSE 3000
CMD ["/app/.venv/bin/uvicorn", "claimtrace.app:app", "--host", "0.0.0.0", "--port", "3000"]
