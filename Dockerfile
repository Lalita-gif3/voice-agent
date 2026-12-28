FROM python:3.12-slim

WORKDIR /workspace
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 \
    FASTEMBED_CACHE_PATH=/cache/fastembed

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Code is mounted at runtime (see docker-compose.yml), so edits need no rebuild.
CMD ["python", "-c", "print('app container ready')"]
