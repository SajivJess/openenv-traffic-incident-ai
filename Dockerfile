# CityGrid Traffic Incident Response Environment - Dockerfile
# For deploying to Hugging Face Spaces

FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for caching
COPY server/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire project
COPY . /app/

# Set environment variables
ENV PYTHONPATH="/app:$PYTHONPATH"
ENV PORT=7860

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD sh -c "python -c \"import os, urllib.request; port = os.environ.get('PORT', '7860'); urllib.request.urlopen(f'http://localhost:{port}/health')\"" || exit 1

# Expose port
EXPOSE 7860

# Run the FastAPI server
CMD ["sh", "-c", "uvicorn server.app:app --host 0.0.0.0 --port ${PORT:-7860}"]
