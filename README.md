# AnimeCut

Тёмный сайт для поиска и скачивания интересных фрагментов из аниме/видео для монтажёров и эдиторов.

## Что уже есть

- `frontend/` — тёмный современный интерфейс в стиле референса.
- `server/app.py` — Python backend для загрузки видео, анализа и нарезки через FFmpeg.
- `data/uploads/` — загруженные исходники.
- `data/segments/` — нарезанные фрагменты MP4/MP3.
- `docs/DEPLOY.md` — как развернуть на сервере.

## Запуск на Linux-сервере

Требования: Linux, Python 3.10+ и FFmpeg с `ffmpeg`/`ffprobe` в `PATH`.

Для Debian/Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y python3 ffmpeg
chmod +x start.sh
./start.sh
```

После запуска открой `http://SERVER_IP:8000`. Для проверки API:

```bash
curl http://127.0.0.1:8000/api/health
```

Скрипт `start.sh` проверяет зависимости и поддерживает переменные `PORT`, `MAX_UPLOAD_MB`, `MAX_URL_MB` и `ALLOWED_ORIGINS`.

Для запуска напрямую:

```bash
python3 server/app.py
```

Для отдельного frontend можно перед подключением `app.js` задать адрес API:

```html
<script>window.ANIMECUT_API_URL = 'https://your-api.example.com';</script>
```

Backend по умолчанию ограничивает загрузку 250 МБ. Значение меняется через `MAX_UPLOAD_MB`; список разрешённых frontend-доменов задаётся через `ALLOWED_ORIGINS`.

## Что делает MVP

- Загружает видеофайл или принимает ссылку.
- Делит анализ на 3 режима:
  - `energy` — быстрый поиск по звуку и темпу;
  - `ai` — рекомендуемый режим (пока расширяемая эвристика);
  - `scenes` — нарезка по сценам.
- Показывает список фрагментов с таймкодами.
- Позволяет скачать MP4 и MP3.

## Важно про AI

Сейчас в проекте заложена архитектура под AI-анализ, но сам “интеллект” сделан как эвристика + FFmpeg. Для полноценного AI-анализа позже можно подключить:

- OpenAI / Claude vision для описания кадров;
- локальные модели scene detection;
- audio-event detection;
- face/character clustering.

## Что докрутить дальше

- Авторизация и личный кабинет.
- История загрузок.
- Каталог уже готовых фрагментов.
- Очередь задач для длинных видео.
- Хранение метаданных в SQLite/PostgreSQL.
