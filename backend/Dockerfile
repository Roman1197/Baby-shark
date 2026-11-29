# Baby Shark API + worker image. Used by Cloud Run (deploy-cloudrun.yml) and docker-compose.prod.yml.
FROM python:3.12-slim
# Lets the deploy clean up only this app's old images on a shared server.
LABEL org.babyshark.app="backend"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN useradd --create-home --uid 1000 app && chown -R app /app
USER app

EXPOSE 8000

# Cloud Run sets $PORT and scales by adding instances, so one process per instance by default.
# docker-compose.prod.yml (VM) overrides this command.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers ${API_WORKERS:-1} --proxy-headers --forwarded-allow-ips='*' --no-access-log --timeout-keep-alive 30"]
