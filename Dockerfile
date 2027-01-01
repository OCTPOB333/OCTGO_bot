# Образ Telegram-бота: универсальный, не привязан к Umbrel или другому серверу.
# Сборка и запуск — через docker-compose.yml (см. README, раздел «Docker и Umbrel OS»).

FROM python:3.12-slim

# Не писать .pyc внутрь контейнера, сразу выводить логи в stdout, не кешировать pip.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# tzdata нужен, чтобы работали TIMEZONE (Europe/Moscow) в расписании и датах,
# а также время в логах контейнера.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Сначала только зависимости: этот слой кешируется, пока requirements.txt не меняется.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Код приложения (без .env, data и таблиц — они приходят из томов и окружения).
COPY animego ./animego
COPY run_bot.py parser_animeGO.py ./

# Постоянные папки для SQLite и Excel; в compose они монтируются томами с хоста.
# Пользователь animego (UID 1000) — контейнер не работает от root.
RUN mkdir -p /app/data /app/excel \
    && useradd --create-home --uid 1000 animego \
    && chown -R animego:animego /app

USER animego

# В контейнере таблица лежит в томе /app/excel (в compose можно переопределить).
ENV EXCEL_DIR=/app/excel

CMD ["python", "run_bot.py"]
