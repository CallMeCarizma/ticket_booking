FROM python:3.12-slim

# Отключаем создание .pyc файлов и буферизацию логов (чтобы logger.info сразу шел в консоль Docker)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Сначала копируем и ставим зависимости — Docker закэширует этот слой,
# и при изменении кода приложения библиотеки не будут скачиваться заново
COPY requirements.txt .
RUN pip install --no-cache-dir --timeout 120 --retries 10 -r requirements.txt
# Копируем весь код проекта
COPY . .

# Создаем обычного пользователя без root-прав (стандарт безопасности в продакшене)
RUN adduser --disabled-password --gecos "" appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# При старте контейнера сначала накатываем миграции, затем запускаем сервер
CMD ["sh", "-c", "alembic upgrade head && uvicorn app:app --host 0.0.0.0 --port 8000"]