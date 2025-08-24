#!/bin/bash

# Скрипт для запуска K6 нагрузочного тестирования
# Поддерживает различные профили нагрузки

set -e

echo "🚀 K6 Load Testing для Orders Service"
echo "===================================="

# Проверяем аргументы
PROFILE=${1:-"main"}
BASE_URL=${2:-"http://localhost:8000"}
ADMIN_KEY=${3:-"super-secret-admin-key"}

if [[ "$PROFILE" == "help" || "$PROFILE" == "-h" || "$PROFILE" == "--help" ]]; then
    echo "Использование: $0 [profile] [base_url] [admin_key]"
    echo ""
    echo "Профили нагрузки:"
    echo "  main      - Основной тест: 100 RPS на 5 минут (по умолчанию)"
    echo "  ramp      - Рамп-ап: плавное нарастание до 100 RPS"
    echo "  stress    - Стресс-тест: 200 RPS на 2 минуты"
    echo "  smoke     - Дымовой тест: 10 RPS на 1 минуту"
    echo "  spike     - Пиковый тест: резкие скачки нагрузки"
    echo ""
    echo "Параметры:"
    echo "  base_url  - URL API (по умолчанию: http://localhost:8000)"
    echo "  admin_key - Ключ администратора (по умолчанию: super-secret-admin-key)"
    echo ""
    echo "Примеры:"
    echo "  $0 main                                    # Основной тест"
    echo "  $0 stress http://localhost:8000 my-key    # Стресс-тест"
    echo "  $0 smoke                                   # Быстрый тест"
    exit 0
fi

echo "Профиль: $PROFILE"
echo "URL: $BASE_URL"
echo ""

# Проверяем доступность K6
if ! command -v k6 &> /dev/null; then
    echo "❌ K6 не установлен"
    echo "Установите K6: https://k6.io/docs/getting-started/installation/"
    echo ""
    echo "Для macOS: brew install k6"
    echo "Для Ubuntu: sudo apt install k6"
    echo "Для Windows: choco install k6"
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

# Настройка переменных окружения
export BASE_URL="$BASE_URL"
export ADMIN_KEY="$ADMIN_KEY"

# Определяем параметры для разных профилей
case $PROFILE in
    "main")
        echo "🎯 Запуск основного теста: 100 RPS на 5 минут"
        k6 run \
            --scenario main_load \
            --summary-trend-stats "avg,min,med,max,p(90),p(95),p(99)" \
            --out json=results/k6-main-$(date +%Y%m%d-%H%M%S).json \
            k6-load-test.js
        ;;
        
    "ramp")
        echo "📈 Запуск рамп-ап теста: плавное нарастание до 100 RPS"
        k6 run \
            --scenario ramp_up \
            --summary-trend-stats "avg,min,med,max,p(90),p(95),p(99)" \
            --out json=results/k6-ramp-$(date +%Y%m%d-%H%M%S).json \
            k6-load-test.js
        ;;
        
    "stress")
        echo "💥 Запуск стресс-теста: 200 RPS на 2 минуты"
        k6 run \
            --scenario stress_test \
            --summary-trend-stats "avg,min,med,max,p(90),p(95),p(99)" \
            --out json=results/k6-stress-$(date +%Y%m%d-%H%M%S).json \
            k6-load-test.js
        ;;
        
    "smoke")
        echo "💨 Запуск дымового теста: 10 RPS на 1 минуту"
        k6 run \
            --vus 5 \
            --duration 1m \
            --rps 10 \
            --summary-trend-stats "avg,min,med,max,p(95)" \
            --out json=results/k6-smoke-$(date +%Y%m%d-%H%M%S).json \
            k6-load-test.js
        ;;
        
    "spike")
        echo "⚡ Запуск пикового теста: резкие скачки нагрузки"
        # Создаем временный файл с конфигурацией пикового теста
        cat > spike-config.js << 'EOF'
export const options = {
    scenarios: {
        spike_test: {
            executor: 'ramping-arrival-rate',
            startRate: 10,
            timeUnit: '1s',
            preAllocatedVUs: 50,
            maxVUs: 200,
            stages: [
                { duration: '30s', target: 10 },  // Начинаем с 10 RPS
                { duration: '10s', target: 200 }, // Резкий скачок до 200 RPS
                { duration: '30s', target: 200 }, // Держим пик
                { duration: '10s', target: 10 },  // Резкий спад
                { duration: '30s', target: 10 },  // Базовая нагрузка
                { duration: '10s', target: 300 }, // Второй пик еще выше
                { duration: '20s', target: 300 }, // Короткий пик
                { duration: '10s', target: 0 },   // Полная остановка
            ],
        }
    },
    thresholds: {
        http_req_duration: ['p(95)<1000'],
        http_req_failed: ['rate<0.1'], // Более мягкие требования для пикового теста
    },
};
EOF
        
        # Объединяем конфигурацию с основным скриптом
        cat spike-config.js k6-load-test.js > spike-test.js
        
        k6 run \
            --summary-trend-stats "avg,min,med,max,p(90),p(95),p(99)" \
            --out json=results/k6-spike-$(date +%Y%m%d-%H%M%S).json \
            spike-test.js
        
        # Очищаем временные файлы
        rm -f spike-config.js spike-test.js
        ;;
        
    *)
        echo "❌ Неизвестный профиль: $PROFILE"
        echo "Доступные профили: main, ramp, stress, smoke, spike"
        echo "Используйте '$0 help' для справки"
        exit 1
        ;;
esac

echo ""
echo "✅ Нагрузочный тест завершен!"
echo ""
echo "📊 Результаты сохранены в директории results/"
echo "📈 Для анализа результатов используйте:"
echo "   k6 convert --output csv results/k6-*.json"
echo "   или откройте JSON файл в K6 Cloud"
