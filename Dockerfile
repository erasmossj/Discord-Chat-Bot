FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY bot ./bot

# /app/data is writable for a SQLite file (DATABASE_URL=sqlite:////app/data/bot.db);
# mount a volume there to keep it between deploys.
RUN useradd --create-home --uid 1000 bot && mkdir data && chown bot data
USER bot

CMD ["python", "app.py"]
