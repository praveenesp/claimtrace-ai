FROM node:24.14.0-bookworm-slim AS frontend
WORKDIR /app/web
COPY web/package*.json ./
RUN --mount=type=secret,id=proxy_ca \
    if [ -f /run/secrets/proxy_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/proxy_ca; fi && npm ci
COPY web/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.10.9 AS uv
FROM python:3.12.13-slim-bookworm
RUN --mount=type=bind,from=uv,source=/uv,target=/tmp/uv \
    --mount=type=bind,source=.,target=/src \
    --mount=type=bind,from=frontend,source=/app/web/dist,target=/frontend \
    --mount=type=secret,id=proxy_ca \
    if [ -f /run/secrets/proxy_ca ]; then export SSL_CERT_FILE=/run/secrets/proxy_ca; fi && \
    mkdir -p /app/web/dist && cd /app && \
    cp /src/pyproject.toml /src/uv.lock /src/alembic.ini ./ && \
    cp -r /src/claimtrace /src/alembic ./ && cp -r /frontend/. web/dist/ && \
    chmod -R a+rX claimtrace alembic alembic.ini web/dist && \
    /tmp/uv --no-cache sync --locked --no-dev && \
    useradd --no-create-home --uid 10001 app
WORKDIR /app
USER app
EXPOSE 3000
CMD ["/app/.venv/bin/uvicorn", "claimtrace.app:app", "--host", "0.0.0.0", "--port", "3000"]
