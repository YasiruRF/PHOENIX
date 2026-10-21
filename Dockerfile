# PHOENIX CVML: API + web UI in one container. Stateless; nothing is written outside temporary directories.
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# DejaVu Sans lets PDFs embed a Unicode font when a name needs characters outside Windows-1252.
RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install ".[api]"

# run as an unprivileged user
RUN useradd --create-home --uid 10001 phoenix
USER phoenix

# Render injects $PORT (default 10000). --proxy-headers makes the rate limiter see the real client address.
ENV PORT=10000
EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn phoenix.api.app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
