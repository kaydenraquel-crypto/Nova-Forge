# Nova Forge Custom Metrics Collector - Docker Image

FROM python:3.11-slim

LABEL maintainer="Nova Forge Team <team@novaforge.dev>"
LABEL description="Custom metrics collector for Nova Forge trading platform"

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY nova-forge-metrics.py .
COPY config/ ./config/

# Create non-root user
RUN useradd -r -s /bin/false metrics && \
    chown -R metrics:metrics /app

USER metrics

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:${METRICS_PORT:-9200}/metrics || exit 1

# Expose metrics port
EXPOSE 9200

# Run the metrics collector
CMD ["python", "nova-forge-metrics.py"]