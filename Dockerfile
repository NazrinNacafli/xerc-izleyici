FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_PATH=/data/expenses.db

WORKDIR /app

RUN groupadd --gid 10001 bot \
    && useradd --system --uid 10001 --gid bot bot \
    && install -d -o bot -g bot /data

COPY bot.py storage.py telegram_api.py get_chat_id.py ./

USER bot
CMD ["python", "bot.py"]
