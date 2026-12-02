# Smart Stock Manager — API Flask + telas, em um único container
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000 \
    DB_PATH=/dados/smart_stock.db

WORKDIR /app

COPY ai/requirements.txt ai/requirements-prod.txt ./ai/
RUN pip install --no-cache-dir -r ai/requirements-prod.txt

COPY ai ./ai
COPY Frontend ./Frontend

# uid 1000: o mesmo dos serviços Java e C#, para todos gravarem no banco compartilhado
RUN useradd --create-home --uid 1000 smart && mkdir -p /dados && chown smart /dados
USER smart
VOLUME ["/dados"]

WORKDIR /app/ai
EXPOSE 5000

# 1 processo com várias threads: o SQLite e a SECRET_KEY ficam consistentes
CMD gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 8 --timeout 60 server:app
