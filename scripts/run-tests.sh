#!/bin/bash

# Скрипт для запуска тестов через Docker

set -e

echo "🚀 Запуск тестовой инфраструктуры..."

# Остановить контейнеры если они запущены
docker compose -f docker-compose.test.yml down

# Запустить тестовую инфраструктуру
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit

# Очистка после тестов
echo "🧹 Очистка тестовых контейнеров..."
docker compose -f docker-compose.test.yml down

echo "✅ Тесты завершены!"
