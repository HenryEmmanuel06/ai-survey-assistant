# Playwright official image pinned to the installed Python package version
# (playwright==1.49.1 -> v1.49.1). Browsers are preinstalled at /ms-playwright.
FROM mcr.microsoft.com/playwright/python:v1.49.1-jammy

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY tests ./tests

# Non-root user (ms-playwright browser deps already available system-wide)
RUN useradd -m appuser && chown -R appuser /app
USER appuser

# Render injects PORT; default for local docker runs.
ENV PORT=8000
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://localhost:{os.environ.get(\"PORT\",\"8000\")}/health',timeout=4)"

# ROLE env switches between API server and RQ worker.
CMD ["sh", "-c", "if [ \"$ROLE\" = \"worker\" ]; then exec python -m app.workers.worker; else exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}; fi"]
