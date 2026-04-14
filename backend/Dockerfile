# ================================================
# LawGent Backend Dockerfile
# ================================================
# Multi-stage build for production deployment
# Supports CPU and GPU (CUDA) modes
#
# Build args:
#   - ENABLE_GPU=true|false (default: false)
#
# ================================================

# ==================== Stage 1: Base ====================
FROM python:3.11-slim-bookworm AS base

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=random \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    libpq-dev \
    libffi-dev \
    libssl-dev \
    # For PDF processing
    poppler-utils \
    # For OCR
    tesseract-ocr \
    tesseract-ocr-hin \
    tesseract-ocr-mar \
    tesseract-ocr-tam \
    tesseract-ocr-tel \
    tesseract-ocr-ben \
    tesseract-ocr-guj \
    tesseract-ocr-kan \
    tesseract-ocr-mal \
    tesseract-ocr-pan \
    # For health checks
    netcat-openbsd \
    # Cleanup
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user for security
RUN groupadd -r lawgent && useradd -r -g lawgent lawgent

# Set work directory
WORKDIR /app


# ==================== Stage 2: Dependencies ====================
FROM base AS dependencies

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --upgrade pip setuptools wheel && \
    pip install -r requirements.txt


# ==================== Stage 3: Production ====================
FROM dependencies AS production

# Copy application code
COPY --chown=lawgent:lawgent . .

# Create necessary directories
RUN mkdir -p /app/logs /app/data /app/uploads && \
    chown -R lawgent:lawgent /app

# Switch to non-root user
USER lawgent

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Default command
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]


# ==================== Stage 4: GPU (CUDA) ====================
FROM nvidia/cuda:12.1.0-runtime-ubuntu22.04 AS gpu-base

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=random \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    CUDA_HOME=/usr/local/cuda

# Install Python and system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 \
    python3.11-venv \
    python3-pip \
    build-essential \
    curl \
    git \
    libpq-dev \
    libffi-dev \
    libssl-dev \
    poppler-utils \
    tesseract-ocr \
    tesseract-ocr-hin \
    netcat-openbsd \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user
RUN groupadd -r lawgent && useradd -r -g lawgent lawgent

WORKDIR /app

# Copy and install requirements
COPY requirements.txt .
RUN pip3 install --upgrade pip setuptools wheel && \
    pip3 install -r requirements.txt

# Copy application
COPY --chown=lawgent:lawgent . .

# Create directories
RUN mkdir -p /app/logs /app/data /app/uploads && \
    chown -R lawgent:lawgent /app

USER lawgent
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]


# ==================== Stage 5: Development ====================
FROM dependencies AS development

# Install development dependencies
RUN pip install \
    pytest \
    pytest-asyncio \
    pytest-cov \
    httpx \
    black \
    isort \
    flake8 \
    mypy \
    pre-commit

# Copy application code
COPY --chown=lawgent:lawgent . .

# Create directories
RUN mkdir -p /app/logs /app/data /app/uploads && \
    chown -R lawgent:lawgent /app

USER lawgent
EXPOSE 8000

# Development command with hot reload
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
