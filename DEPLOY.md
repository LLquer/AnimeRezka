# Публичный бесплатный демо-деплой AnimeCut

AnimeCut состоит из двух частей:

- `frontend/` — статические HTML/CSS/JS-файлы;
- `server/` — Python API, которому нужны FFmpeg и временное место на диске.

## Ограничения бесплатного демо

Бесплатные платформы могут усыплять backend после простоя, ограничивать CPU, размер запроса и место на диске. Результаты обработки временные и могут удаляться при перезапуске. Для больших видео и постоянного хранения потребуется VPS или managed worker.

## Рекомендуемая схема

1. Создай публичный репозиторий без секретов.
2. Размести папку `frontend/` на Cloudflare Pages или GitHub Pages.
3. Размести Python backend на сервисе, где разрешены Python и FFmpeg (например, Render или другой доступный бесплатный контейнерный хостинг).
4. Команда запуска backend:

```bash
python server/app.py
```

5. Укажи переменные окружения:

```text
PORT=8000
MAX_UPLOAD_MB=250
MAX_URL_MB=250
ALLOWED_ORIGINS=https://your-frontend.example.com
```

6. Перед публикацией проверь `https://your-api.example.com/api/health`. Поле `ffmpeg` должно быть `true`.
7. В HTML frontend перед `app.js` укажи адрес backend:

```html
<script>window.ANIMECUT_API_URL = 'https://your-api.example.com';</script>
```

Если frontend и backend находятся на одном домене, оставь значение пустым.

## FFmpeg

На backend должен быть доступен `ffmpeg` и `ffprobe` в `PATH`. Если хостинг устанавливает их в отдельную папку, задай:

```text
FFMPEG_PATH=/path/to/ffmpeg
FFPROBE_PATH=/path/to/ffprobe
```

## Безопасность перед открытием доступа

- Не добавляй API-ключи и пароли в репозиторий.
- Оставляй `ALLOWED_ORIGINS` равным адресу опубликованного frontend, а `*` используй только для локальной проверки.
- Ограничивай размер входного файла через `MAX_UPLOAD_MB`.
- Не принимай ссылки с неизвестными схемами: backend разрешает только HTTP и HTTPS.
- Используй HTTPS на frontend и backend.
- Результаты и исходники хранятся временно; для production добавь очистку, очередь и объектное хранилище.

## Развёртывание на Linux VPS

Пример для Debian/Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y python3 ffmpeg
cd /opt
# Скопируй сюда папку AnimeCutLinux
cd AnimeCutLinux
chmod +x start.sh
ALLOWED_ORIGINS=https://your-domain.example ./start.sh
```

Для постоянного запуска рекомендуется systemd. Создай `/etc/systemd/system/animecut.service`:

```ini
[Unit]
Description=AnimeCut video clipping service
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/AnimeCutLinux
ExecStart=/opt/AnimeCutLinux/start.sh
Restart=always
RestartSec=5
Environment=PORT=8000
Environment=MAX_UPLOAD_MB=250
Environment=MAX_URL_MB=250
Environment=ALLOWED_ORIGINS=https://your-frontend.example

[Install]
WantedBy=multi-user.target
```

Затем выполни:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now animecut
curl http://127.0.0.1:8000/api/health
```

Перед публичным доступом поставь reverse proxy с HTTPS (например, Nginx), укажи реальный `ALLOWED_ORIGINS` и открой только нужные порты. Не запускай приложение от root.

После покупки сервера перенеси backend на VPS, установи FFmpeg, добавь reverse proxy с HTTPS, очередь задач и S3-совместимое хранилище. Frontend можно оставить на статическом хостинге, а API направить на постоянный домен.
