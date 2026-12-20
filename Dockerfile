# ---- Base image ----
# Official Python 3.14 image, "slim" variant: a small Debian base with only what Python needs.
# It is multi-architecture, so it runs natively on Apple Silicon (arm64) and on GitHub runners (amd64).
FROM python:3.14-slim

# PYTHONDONTWRITEBYTECODE: do not create __pycache__ files inside the image.
# PYTHONUNBUFFERED: print logs immediately, so `docker logs` (and later Loki) see them in real time.
# PIP_NO_CACHE_DIR / PIP_DISABLE_PIP_VERSION_CHECK: keep the image small and the build output clean.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# All following commands run inside /app in the image.
WORKDIR /app

# Copy ONLY the requirements first and install them.
# Docker caches each step (layer): if requirements.txt has not changed,
# this slow step is reused on the next build even when the code changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

# Now copy the application code (tests are not needed in the production image).
COPY app/ ./app/

# Security: do not run as root. Create a normal user and switch to it.
RUN useradd --create-home --uid 10001 appuser
USER appuser

# Documents that the app listens on port 8000 inside the container.
EXPOSE 8000

# Docker checks /health every 30 seconds and marks the container "healthy" or "unhealthy".
# Uses Python's standard library, so no extra tool (like curl) has to be installed.
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health', timeout=2).status == 200 else 1)"

# The command that starts the app. 0.0.0.0 = accept connections from outside the container.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
