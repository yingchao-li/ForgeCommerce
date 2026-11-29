FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml ./
COPY forge_api ./forge_api
COPY alembic.ini ./
COPY alembic ./alembic
RUN pip install . && useradd --system --uid 10001 forge && chown -R forge /app
USER forge
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=10 CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"
# Migrations run on start; seeding is opt-in (SEED_ON_START=true) so production-like runs never get demo data by accident.
CMD ["sh", "-c", "alembic upgrade head && ( [ \"$SEED_ON_START\" = \"true\" ] && python -m forge_api.seed || true ) && exec uvicorn forge_api.main:app --host 0.0.0.0 --port 8000"]
