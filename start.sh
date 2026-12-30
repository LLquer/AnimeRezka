#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

: "${PORT:=8000}"
: "${MAX_UPLOAD_MB:=250}"
: "${MAX_URL_MB:=250}"
: "${ALLOWED_ORIGINS:=*}"

command -v python3 >/dev/null 2>&1 || { echo "Error: python3 is required" >&2; exit 1; }
command -v ffmpeg >/dev/null 2>&1 || { echo "Error: ffmpeg is required (install with: sudo apt-get install -y ffmpeg)" >&2; exit 1; }
command -v ffprobe >/dev/null 2>&1 || { echo "Error: ffprobe is required (install with: sudo apt-get install -y ffmpeg)" >&2; exit 1; }

exec env PORT="$PORT" MAX_UPLOAD_MB="$MAX_UPLOAD_MB" MAX_URL_MB="$MAX_URL_MB" ALLOWED_ORIGINS="$ALLOWED_ORIGINS" \
  python3 server/app.py
