#!/bin/bash

# Скрипт для запуска тестов локально (с внешними сервисами в Docker)

set -e

echo "🐘 Запуск PostgreSQL и Redis для тестов..."

# Остановить существующие тестовые контейнеры
docker compose -f docker-compose.test.yml stop postgres-test redis-test 2>/dev/null || true

# Запустить только базу данных и Redis
docker compose -f docker-compose.test.yml up -d postgres-test redis-test

echo "⏳ Ожидание готовности сервисов..."
sleep 10

# Проверить что сервисы готовы
echo "🔍 Проверка подключения к PostgreSQL..."
until docker compose -f docker-compose.test.yml exec -T postgres-test pg_isready -U orders_user -d orders_test; do
  echo "Ожидание PostgreSQL..."
  sleep 2
done

echo "🔍 Проверка подключения к Redis..."
until docker compose -f docker-compose.test.yml exec -T redis-test redis-cli ping; do
  echo "Ожидание Redis..."
  sleep 2
done

echo "📊 Загрузка переменных окружения для тестов..."
export $(cat .env.test | xargs)

echo "🗃️ Запуск миграций..."
alembic upgrade head

echo "🧪 Запуск тестов..."
python -m pytest tests/ -v

echo "🧹 Остановка тестовых сервисов..."
docker compose -f docker-compose.test.yml stop postgres-test redis-test

echo "✅ Тесты завершены!"
