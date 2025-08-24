#!/bin/bash

# Скрипт для запуска генерации тестовых данных
# Поддерживает как SQL, так и Python генерацию

set -e

echo "🚀 Генератор тестовых данных"
echo "================================"

# Проверяем аргументы
METHOD=${1:-"python"}
COUNT=${2:-100}

if [[ "$METHOD" == "help" || "$METHOD" == "-h" || "$METHOD" == "--help" ]]; then
    echo "Использование: $0 [method] [count]"
    echo ""
    echo "Методы:"
    echo "  python  - Генерация через API (по умолчанию)"
    echo "  sql     - Генерация через SQL скрипт"
    echo ""
    echo "Параметры:"
    echo "  count   - Количество записей (по умолчанию: 100)"
    echo ""
    echo "Примеры:"
    echo "  $0 python 50    # 50 записей через API"
    echo "  $0 sql 200      # 200 записей через SQL"
    echo "  $0 python       # 100 записей через API (по умолчанию)"
    exit 0
fi

echo "Метод: $METHOD"
echo "Количество: $COUNT"
echo ""

case $METHOD in
    "python")
        echo "🐍 Запуск Python генератора..."
        
        # Проверяем что сервер запущен
        if ! curl -s http://localhost:8000/healthz > /dev/null; then
            echo "❌ Сервер не запущен на http://localhost:8000"
            echo "Запустите сервер: docker-compose up -d"
            exit 1
        fi
        
        # Запускаем Python скрипт
        cd "$(dirname "$0")/.."
        python3 scripts/generate_data.py
        ;;
        
    "sql")
        echo "🗄️  Запуск SQL генератора..."
        
        # Проверяем что PostgreSQL запущен
        if ! docker-compose ps postgres | grep -q "Up"; then
            echo "❌ PostgreSQL не запущен"
            echo "Запустите: docker-compose up -d postgres"
            exit 1
        fi
        
        # Выполняем SQL скрипт
        cd "$(dirname "$0")/.."
        docker-compose exec -T postgres psql -U orders_user -d orders_db -f /app/scripts/generate_test_data.sql
        ;;
        
    *)
        echo "❌ Неизвестный метод: $METHOD"
        echo "Используйте: python или sql"
        exit 1
        ;;
esac

echo ""
echo "✅ Генерация завершена!"
echo ""
echo "📊 Проверить данные можно через:"
echo "   - API: http://localhost:8000/docs"
echo "   - Продукты: http://localhost:8000/products/"
echo "   - Заказы: http://localhost:8000/orders/"
