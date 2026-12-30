FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PORT=8000 \
    MAX_UPLOAD_MB=250 \
    MAX_URL_MB=250 \
    ALLOWED_ORIGINS=*

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . /app
RUN chmod +x /app/start.sh \
    && mkdir -p /app/data/uploads /app/data/segments

EXPOSE 8000
CMD ["./start.sh"]
