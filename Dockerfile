# ── Optimizer IMG Web App Dockerfile ──────────────────────────────────────────
FROM python:3.11-slim

# Install C system dependencies for LibRaw and LibHEIF support in Ubuntu
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libraw-dev \
    libheif-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy dependency definition
COPY requirements.txt .

# Install Python packages
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . .

# Expose port 8000
EXPOSE 8000

# Start FastAPI web server using Uvicorn
CMD ["python", "main.py"]
