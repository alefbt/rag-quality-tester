# =============================================================================
# ULVS - Universal Local Verification Station
# Production-grade FastAPI container
# =============================================================================

FROM python:3.11-slim

# Metadata
LABEL maintainer="ULVS Team"
LABEL description="Universal Local Verification Station - Black Box LLM Verification Service"
LABEL version="1.0.0"

# Environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN groupadd --gid 1000 ulvs \
    && useradd --uid 1000 --gid ulvs --shell /bin/bash --create-home ulvs

# Set working directory
WORKDIR /app

# Create directories that deepeval needs
RUN mkdir -p /home/ulvs/.deepeval && chown -R ulvs:ulvs /home/ulvs/.deepeval

# Copy dependency files first (for layer caching)
COPY pyproject.toml ./

# Install Python dependencies
RUN pip install --upgrade pip \
    && pip install .

# Copy application code
COPY --chown=ulvs:ulvs app/ ./app/

# Switch to non-root user
USER ulvs

# Set HOME explicitly for deepeval
ENV HOME=/home/ulvs

# Expose API port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
