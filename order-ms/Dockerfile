# ============================================
# OrderMS Dockerfile
# Team 5 - Hospital-D
# E.1.2: Consumer microservice containerization
# ============================================

FROM python:3.11-slim

LABEL maintainer="Team 5 - Hospital-D"
LABEL service="OrderMS"
LABEL version="1.0.0"

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (for better caching)
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY main.py .

# E.1.2: Expose port 8082
EXPOSE 8082

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8082/health', timeout=5)" || exit 1

# E.1.2: Define entry point
CMD ["python", "-u", "main.py"]