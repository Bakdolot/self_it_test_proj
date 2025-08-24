#!/bin/bash

# Скрипт для запуска Locust нагрузочного тестирования
# Поддерживает различные режимы и конфигурации

set -e

echo "🐝 Locust Load Testing для Orders Service"
echo "========================================"

# Проверяем аргументы
MODE=${1:-"web"}
USERS=${2:-100}
SPAWN_RATE=${3:-10}
RUN_TIME=${4:-"5m"}
BASE_URL=${5:-"http://localhost:8000"}

if [[ "$MODE" == "help" || "$MODE" == "-h" || "$MODE" == "--help" ]]; then
    echo "Использование: $0 [mode] [users] [spawn_rate] [run_time] [base_url]"
    echo ""
    echo "Режимы запуска:"
    echo "  web       - Web UI режим (по умолчанию)"
    echo "  headless  - Headless режим (без UI)"
    echo "  master    - Master node для распределенного тестирования"
    echo "  worker    - Worker node для распределенного тестирования"
    echo "  smoke     - Быстрый дымовой тест"
    echo "  stress    - Стресс-тест с высокой нагрузкой"
    echo ""
    echo "Параметры:"
    echo "  users      - Количество виртуальных пользователей (по умолчанию: 100)"
    echo "  spawn_rate - Скорость добавления пользователей/сек (по умолчанию: 10)"
    echo "  run_time   - Время выполнения теста (по умолчанию: 5m)"
    echo "  base_url   - URL API (по умолчанию: http://localhost:8000)"
    echo ""
    echo "Примеры:"
    echo "  $0 web                           # Web UI на http://localhost:8089"
    echo "  $0 headless 100 10 5m           # 100 пользователей, 5 минут"
    echo "  $0 stress 200 20 10m            # Стресс-тест"
    echo "  $0 smoke                         # Быстрый тест"
    exit 0
fi

echo "Режим: $MODE"
echo "Пользователи: $USERS"
echo "Spawn rate: $SPAWN_RATE/сек"
echo "Время выполнения: $RUN_TIME"
echo "URL: $BASE_URL"
echo ""

# Проверяем доступность Python и Locust
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 не установлен"
    exit 1
fi

if ! python3 -c "import locust" &> /dev/null; then
    echo "❌ Locust не установлен"
    echo "Установите Locust: pip install locust"
    exit 1
fi

# Проверяем доступность API
echo "🔍 Проверка доступности API..."
if ! curl -s "$BASE_URL/healthz" > /dev/null; then
    echo "❌ API недоступен по адресу $BASE_URL"
    echo "Убедитесь, что сервер запущен:"
    echo "  docker compose up -d"
    exit 1
fi

echo "✅ API доступен"

# Переходим в директорию со скриптами
cd "$(dirname "$0")"

# Создаем директорию для результатов
mkdir -p results

# Настройка переменных окружения
export BASE_URL="$BASE_URL"

# Определяем параметры для разных режимов
case $MODE in
    "web")
        echo "🌐 Запуск Locust в Web UI режиме"
        echo "Откройте браузер: http://localhost:8089"
        echo ""
        
        locust \
            -f locust-load-test.py \
            --host="$BASE_URL" \
            --web-host=0.0.0.0 \
            --web-port=8089
        ;;
        
    "headless")
        echo "🎯 Запуск headless теста: $USERS пользователей на $RUN_TIME"
        
        TIMESTAMP=$(date +%Y%m%d-%H%M%S)
        
        locust \
            -f locust-load-test.py \
            --host="$BASE_URL" \
            --headless \
            --users "$USERS" \
            --spawn-rate "$SPAWN_RATE" \
            --run-time "$RUN_TIME" \
            --html "results/locust-report-$TIMESTAMP.html" \
            --csv "results/locust-stats-$TIMESTAMP" \
            --logfile "results/locust-$TIMESTAMP.log" \
            --loglevel INFO
        ;;
        
    "master")
        echo "👑 Запуск Master node для распределенного тестирования"
        echo "Ожидание подключения Worker nodes..."
        echo ""
        
        locust \
            -f locust-load-test.py \
            --host="$BASE_URL" \
            --master \
            --web-host=0.0.0.0 \
            --web-port=8089 \
            --expect-workers=2
        ;;
        
    "worker")
        echo "👷 Запуск Worker node"
        MASTER_HOST=${6:-"127.0.0.1"}
        echo "Подключение к Master: $MASTER_HOST"
        
        locust \
            -f locust-load-test.py \
            --worker \
            --master-host="$MASTER_HOST"
        ;;
        
    "smoke")
        echo "💨 Запуск дымового теста: 10 пользователей на 1 минуту"
        
        TIMESTAMP=$(date +%Y%m%d-%H%M%S)
        
        locust \
            -f locust-load-test.py \
            --host="$BASE_URL" \
            --headless \
            --users 10 \
            --spawn-rate 5 \
            --run-time 1m \
            --html "results/locust-smoke-$TIMESTAMP.html" \
            --csv "results/locust-smoke-$TIMESTAMP"
        ;;
        
    "stress")
        echo "💥 Запуск стресс-теста: $USERS пользователей на $RUN_TIME"
        
        # Увеличиваем параметры для стресс-теста
        STRESS_USERS=${USERS:-200}
        STRESS_SPAWN_RATE=${SPAWN_RATE:-20}
        STRESS_TIME=${RUN_TIME:-10m}
        
        TIMESTAMP=$(date +%Y%m%d-%H%M%S)
        
        locust \
            -f locust-load-test.py \
            --host="$BASE_URL" \
            --headless \
            --users "$STRESS_USERS" \
            --spawn-rate "$STRESS_SPAWN_RATE" \
            --run-time "$STRESS_TIME" \
            --html "results/locust-stress-$TIMESTAMP.html" \
            --csv "results/locust-stress-$TIMESTAMP" \
            --logfile "results/locust-stress-$TIMESTAMP.log" \
            --loglevel WARNING
        ;;
        
    *)
        echo "❌ Неизвестный режим: $MODE"
        echo "Доступные режимы: web, headless, master, worker, smoke, stress"
        echo "Используйте '$0 help' для справки"
        exit 1
        ;;
esac

if [[ "$MODE" != "web" && "$MODE" != "master" && "$MODE" != "worker" ]]; then
    echo ""
    echo "✅ Нагрузочный тест завершен!"
    echo ""
    echo "📊 Результаты сохранены в директории results/"
    echo "📈 HTML отчет: results/locust-*-$(date +%Y%m%d)*.html"
    echo "📋 CSV данные: results/locust-*-$(date +%Y%m%d)*.csv"
    echo "📝 Логи: results/locust-*-$(date +%Y%m%d)*.log"
fi
