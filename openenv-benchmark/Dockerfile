FROM python:3.10-slim

LABEL maintainer="openenv-hackathon"
LABEL description="Frontend Engineering OpenEnv Benchmark — HF Spaces Deployment"

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
RUN pip install --no-cache-dir \
    pydantic>=2.0 \
    openai>=1.0 \
    fastapi>=0.110 \
    uvicorn[standard]>=0.27

# Copy application files
COPY environment.py .
COPY inference.py .
COPY openenv.yaml .
COPY server.py .
COPY README.md .

# Expose the HF Spaces standard port
EXPOSE 7860

# Health check
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:7860/health')" || exit 1

# Run the FastAPI server
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "7860"]
