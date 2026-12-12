# Use Python 3.11 slim image as base
#
# Built in stages so that the tests can have tools the running app must not carry:
#   base        everything the app needs
#   test        base plus node, to run the browser-side JavaScript under test
#               (build it with: docker build --target test -t moclo-library-tool:test .)
#   production  the default, identical to base: no test tooling ships with the app
FROM python:3.11-slim AS base

# Set working directory
WORKDIR /app

# Install system dependencies
# Cairo and related libraries are required for cairosvg (SVG to PNG conversion)
RUN apt-get update && apt-get install -y \
    gcc \
    libcairo2 \
    libcairo2-dev \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user for security
RUN useradd -m -u 1000 appuser && \
    mkdir -p /data && \
    chown -R appuser:appuser /app /data

# Copy requirements file
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir gunicorn==21.2.0

# Copy application files
COPY app/ ./app/
COPY seed_data.example.json ./seed_data.example.json

# Switch to non-root user
USER appuser

# Expose port 5000 for Flask
EXPOSE 5000

# Set environment variables
ENV FLASK_APP=app.main
ENV PYTHONUNBUFFERED=1
ENV DATABASE_PATH=/data/moclo.db

# Health check to ensure the application is running
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')" || exit 1

# Run the application with gunicorn for production
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--timeout", "120", "app.main:app"]


# --- test -------------------------------------------------------------------
# The reaction-volume rules live in app/static/js/reaction_volumes.js and run in
# the browser, so testing what they actually do means running the real file.
# Node is here and not in the image that serves the app.
FROM base AS test
USER root
RUN apt-get update && apt-get install -y --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*
USER appuser


# --- production (the default stage: keep it last) ---------------------------
FROM base AS production
