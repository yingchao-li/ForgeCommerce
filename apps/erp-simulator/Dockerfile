FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml ./
COPY erp_sim ./erp_sim
RUN pip install . && useradd --system --uid 10001 erp && mkdir /data && chown erp /data
USER erp
ENV ERP_DB_PATH=/data/erp.db
EXPOSE 9000
HEALTHCHECK --interval=10s --timeout=3s --retries=10 CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:9000/health').status==200 else 1)"
CMD ["uvicorn", "erp_sim.main:app", "--host", "0.0.0.0", "--port", "9000"]
