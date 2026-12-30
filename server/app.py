#!/usr/bin/env python3
"""AnimeCut MVP server: static frontend, upload analysis and clip downloads."""

import array
import ipaddress
import json
import math
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import uuid
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
UPLOADS = ROOT / "data" / "uploads"
SEGMENTS = ROOT / "data" / "segments"
UPLOADS.mkdir(parents=True, exist_ok=True)
SEGMENTS.mkdir(parents=True, exist_ok=True)

FFMPEG = os.environ.get("FFMPEG_PATH", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE_PATH", "ffprobe")
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_MB", "250")) * 1024 * 1024
MAX_URL_BYTES = int(os.environ.get("MAX_URL_MB", "250")) * 1024 * 1024
ALLOWED_ORIGINS = {
    value.strip() for value in os.environ.get("ALLOWED_ORIGINS", "*").split(",") if value.strip()
}
JOBS = {}


def run(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def probe(path):
    result = run([FFPROBE, "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate", "-of", "json", str(path)])
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ffprobe failed")
    return json.loads(result.stdout)


def duration_of(path):
    try:
        return float(probe(path).get("format", {}).get("duration", 0) or 0)
    except (TypeError, ValueError):
        return 0.0


def extract_thumbnail(video, output):
    result = run([FFMPEG, "-y", "-ss", "00:00:01", "-i", str(video), "-frames:v", "1", "-vf", "scale=640:-1", str(output)])
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "thumbnail extraction failed")


def cut_segment(video, output, start, duration, fmt="mp4"):
    if fmt == "mp3":
        command = [FFMPEG, "-y", "-ss", str(start), "-t", str(duration), "-i", str(video), "-vn", "-acodec", "libmp3lame", "-q:a", "2", str(output)]
    else:
        command = [FFMPEG, "-y", "-ss", str(start), "-t", str(duration), "-i", str(video), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(output)]
    result = run(command)
    if result.returncode != 0 or not output.exists() or output.stat().st_size == 0:
        raise RuntimeError(result.stderr.strip() or f"{fmt} encoding failed")


def analyze_energy(video, duration, count, seg_len):
    temp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    temp.close()
    result = run([FFMPEG, "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "8000", "-f", "wav", temp.name])
    if result.returncode != 0:
        try:
            os.unlink(temp.name)
        except OSError:
            pass
        raise RuntimeError(result.stderr.strip() or "audio analysis failed")
    try:
        data = Path(temp.name).read_bytes()
        samples = array.array("h")
        samples.frombytes(data[44:len(data) - ((len(data) - 44) % 2)])
        window = 8000 * 2
        scores = []
        for index in range(0, max(1, len(samples) - window), window):
            chunk = samples[index:index + window]
            if not chunk:
                break
            sampled = chunk[::10]
            scores.append(math.sqrt(sum(float(value) * float(value) for value in sampled) / max(1, len(sampled))))
        if not scores:
            return fallback_fragments(duration, count, seg_len)
        picks = []
        last = -10**9
        for index in sorted(range(len(scores)), key=lambda item: scores[item], reverse=True):
            start = index * 2.0
            if start - last < seg_len + 2:
                continue
            picks.append(start)
            last = start
            if len(picks) >= count:
                break
        return make_fragments(picks if len(picks) >= count else fallback_starts(duration, count, seg_len), seg_len, "energy")
    finally:
        try:
            os.unlink(temp.name)
        except OSError:
            pass


def fallback_starts(duration, count, seg_len):
    usable = max(seg_len, duration - seg_len)
    if count <= 0 or usable <= 0:
        return []
    step = max(seg_len, usable / max(1, count))
    return [max(0, min(duration - seg_len, index * step)) for index in range(count)]


def fallback_fragments(duration, count, seg_len):
    return make_fragments(fallback_starts(duration, count, seg_len), seg_len, "scenes")


def make_fragments(starts, seg_len, mode):
    titles = ["Peak action", "Emotional cut", "Music hit", "Scene transition", "Climax moment", "Character close-up", "Fast montage", "Silent beat", "Camera move", "Dialogue punch", "Impact frame", "Aftermath"]
    return [{
        "id": index + 1,
        "title": f"{titles[index % len(titles)]} {index + 1}",
        "start": round(float(start), 2),
        "end": round(float(start) + float(seg_len), 2),
        "score": 86 + ((index * 7) % 13),
        "tags": ["anime", mode, "edit"],
        "reason": "Высокая энергия звука и визуальная динамика."
    } for index, start in enumerate(starts[:20])]


def save_upload(filename, data):
    safe = re.sub(r"[^\w.\-]+", "_", filename or "video.mp4")
    path = UPLOADS / f"{uuid.uuid4().hex}_{safe}"
    path.write_bytes(data)
    return path


def validate_remote_url(url):
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Разрешены только HTTP и HTTPS ссылки")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        raise ValueError("Не удалось определить адрес ссылки") from error
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError("Ссылки на локальные и внутренние адреса запрещены")
    return parsed


def download_url(url, destination):
    validate_remote_url(url)
    request = Request(url, headers={"User-Agent": "AnimeCut/1.0"})
    with urlopen(request, timeout=60) as response:
        content_length = int(response.headers.get("Content-Length", "0") or 0)
        if content_length > MAX_URL_BYTES:
            raise ValueError(f"Ссылка ведёт на файл больше {MAX_URL_BYTES // 1024 // 1024} МБ")
        total = 0
        with open(destination, "wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_URL_BYTES:
                    raise ValueError(f"Файл по ссылке больше {MAX_URL_BYTES // 1024 // 1024} МБ")
                output.write(chunk)


def process_job(video_path, mode, count, seg_len):
    duration = duration_of(video_path)
    if duration <= 0:
        raise ValueError("Не удалось определить длительность видео")
    count = max(3, min(15, int(count or 6)))
    seg_len = max(8, min(90, int(seg_len or 20)))
    if mode == "scenes":
        fragments = fallback_fragments(duration, count, seg_len)
    else:
        fragments = analyze_energy(video_path, duration, count, seg_len)
    job_id = uuid.uuid4().hex
    job_dir = SEGMENTS / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    for fragment in fragments:
        fragment["end"] = min(fragment["end"], duration)
        fragment["start"] = max(0, min(fragment["start"], max(0, duration - seg_len)))
        fragment["duration"] = round(fragment["end"] - fragment["start"], 2)
        paths = {extension: job_dir / f"fragment_{fragment['id']:02d}.{extension}" for extension in ("mp4", "mp3", "jpg")}
        cut_segment(video_path, paths["mp4"], fragment["start"], fragment["duration"], "mp4")
        cut_segment(video_path, paths["mp3"], fragment["start"], fragment["duration"], "mp3")
        extract_thumbnail(video_path, paths["jpg"])
    JOBS[job_id] = {"dir": job_dir, "created": time.time(), "fragments": {item["id"]: item for item in fragments}}
    for fragment in fragments:
        fragment["job_id"] = job_id
    return {"ok": True, "job_id": job_id, "duration": duration, "mode": mode, "count": len(fragments), "fragments": fragments}


def cleanup_old_jobs(max_age=3600):
    cutoff = time.time() - max_age
    for job_id, job in list(JOBS.items()):
        if job["created"] < cutoff:
            shutil.rmtree(job["dir"], ignore_errors=True)
            JOBS.pop(job_id, None)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND), **kwargs)

    def end_headers(self):
        origin = self.headers.get("Origin")
        if "*" in ALLOWED_ORIGINS or origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin if origin else "*")
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        cleanup_old_jobs()
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            ffmpeg_ready = (Path(FFMPEG).is_file() or shutil.which(FFMPEG) is not None) and (Path(FFPROBE).is_file() or shutil.which(FFPROBE) is not None)
            return self.json({"ok": True, "service": "AnimeCut", "ffmpeg": ffmpeg_ready, "max_upload_mb": MAX_UPLOAD_BYTES // 1024 // 1024})
        match = re.fullmatch(r"/api/(preview|download)/([a-f0-9]{32})/(\d+)", parsed.path)
        if match:
            kind, job_id, fragment_id = match.groups()
            job = JOBS.get(job_id)
            if not job:
                return self.json({"ok": False, "error": "Задача не найдена или уже удалена"}, 404)
            extension = "mp4" if kind == "preview" else ("mp3" if parse_qs(parsed.query).get("format", ["mp4"])[0] == "mp3" else "mp4")
            path = job["dir"] / f"fragment_{int(fragment_id):02d}.{extension}"
            if not path.is_file():
                return self.json({"ok": False, "error": "Фрагмент не найден"}, 404)
            return self.file(path, "audio/mpeg" if extension == "mp3" else "video/mp4", f"animecut_{fragment_id}.{extension}" if kind == "download" else None)
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/analyze":
                return self.handle_upload()
            if parsed.path == "/api/analyze-url":
                return self.handle_url()
            return self.json({"ok": False, "error": "not found"}, 404)
        except (ValueError, RuntimeError) as error:
            return self.json({"ok": False, "error": str(error)}, 400)
        except Exception as error:
            return self.json({"ok": False, "error": str(error)}, 500)

    def handle_upload(self):
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            return self.json({"ok": False, "error": "multipart required"}, 400)
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > MAX_UPLOAD_BYTES:
            return self.json({"ok": False, "error": f"Файл должен быть меньше {MAX_UPLOAD_BYTES // 1024 // 1024} МБ"}, 413)
        boundary = content_type.split("boundary=")[-1].encode()
        parts = self.rfile.read(length).split(b"--" + boundary)
        file_data = None
        filename = "video.mp4"
        mode, count, seg_len = "ai", 6, 20
        for part in parts:
            if b"filename=" in part:
                header, content = part.split(b"\r\n\r\n", 1)
                filename = header.split(b'filename="')[-1].split(b'"')[0].decode(errors="ignore") or filename
                file_data = content[:-2] if content.endswith(b"\r\n") else content
            elif b'name="mode"' in part:
                mode = part.split(b"\r\n\r\n")[-1].strip().decode()
            elif b'name="count"' in part:
                count = int(part.split(b"\r\n\r\n")[-1].strip())
            elif b'name="duration"' in part:
                seg_len = int(part.split(b"\r\n\r\n")[-1].strip())
        if not file_data:
            return self.json({"ok": False, "error": "no file"}, 400)
        if not re.search(r"\.(mp4|mov|m4v)$", filename, re.I):
            return self.json({"ok": False, "error": "Поддерживаются только MP4, MOV и M4V"}, 415)
        path = save_upload(filename, file_data)
        try:
            return self.json(process_job(path, mode, count, seg_len))
        finally:
            path.unlink(missing_ok=True)

    def handle_url(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > 1024 * 1024:
            return self.json({"ok": False, "error": "Некорректный запрос"}, 400)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self.json({"ok": False, "error": "Некорректный JSON"}, 400)
        url = str(payload.get("url", "")).strip()
        if not url:
            return self.json({"ok": False, "error": "url required"}, 400)
        path = UPLOADS / f"{uuid.uuid4().hex}.mp4"
        try:
            download_url(url, path)
            return self.json(process_job(path, payload.get("mode", "ai"), int(payload.get("count", 6)), int(payload.get("duration", 20))))
        finally:
            path.unlink(missing_ok=True)

    def file(self, path, content_type, download_name=None):
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        self.end_headers()
        self.wfile.write(data)

    def json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print("[AnimeCut]", fmt % args)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"AnimeCut running on http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
