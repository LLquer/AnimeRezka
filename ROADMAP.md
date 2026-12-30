# AnimeCut deployment notes

## Цель

Сделать сайт, где пользователь может:

- загрузить видео;
- выбрать один из 3 вариантов анализа;
- получить список интересных моментов;
- смотреть фрагменты на сайте;
- скачивать MP4 и MP3.

## Текущая реализация

- `frontend/index.html`
- `frontend/styles.css`
- `frontend/app.js`
- `server/app.py`

## Что ещё нужно для production

1. Установить FFmpeg на сервере.
2. Настроить запуск Python backend.
3. Подключить домен и HTTPS.
4. Добавить авторизацию.
5. Добавить очередь обработки видео.
6. Добавить AI-анализ (Claude/OpenAI/локальная модель).

## Рекомендация по стеку

- Frontend: HTML/CSS/JS или React/Vue позже.
- Backend: Python + FFmpeg.
- DB: SQLite на старте, PostgreSQL потом.
- Hosting: shared хватит для MVP, но для роста лучше VPS.
