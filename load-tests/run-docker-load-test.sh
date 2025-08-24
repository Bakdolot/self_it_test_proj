#!/bin/bash

# Скрипт для запуска нагрузочного тестирования через Docker
# Поддерживает K6, Locust и мониторинг

set -e

echo "🐳 Docker Load Testing для Orders Service"
echo "========================================"

# Проверяем аргументы
TOOL=${1:-"locust"}
MODE=${2:-"headless"}
MONITORING=${3:-"false"}

if [[ "$TOOL" == "help" || "$TOOL" == "-h" || "$TOOL" == "--help" ]]; then
    echo "Использование: $0 [tool] [mode] [monitoring]"
    echo ""
    echo "Инструменты:"
    echo "  k6      - K6 нагрузочное тестирование"
    echo "  locust  - Locust нагрузочное тестирование (по умолчанию)"
    echo "  both    - Запуск обоих инструментов последовательно"
    echo ""
    echo "Режимы:"
    echo "  headless     - Автоматический режим без UI (по умолчанию)"
    echo "  distributed  - Распределенное тестирование (только Locust)"
    echo "  web          - Web UI режим (только Locust)"
    echo ""
    echo "Мониторинг:"
    echo "  true   - Запустить Grafana + Prometheus для мониторинга"
    echo "  false  - Без мониторинга (по умолчанию)"
    echo ""
    echo "Примеры:"
    echo "  $0 k6                           # K6 тест"
    echo "  $0 locust distributed          # Locust распределенный"
    echo "  $0 locust web true             # Locust Web UI + мониторинг"
    echo "  $0 both headless               # K6 + Locust последовательно"
    exit 0
fi

echo "Инструмент: $TOOL"
echo "Режим: $MODE"
echo "Мониторинг: $MONITORING"
echo ""

# Проверяем доступность Docker Compose
if ! command -v docker &> /dev/null; then
    echo "❌ Docker не установлен"
    exit 1
fi

if ! docker compose version &> /dev/null; then
    echo "❌ Docker Compose v2 не доступен"
    echo "Убедитесь, что установлена актуальная версия Docker"
    exit 1
fi

# Переходим в директорию со скриптами
cd "$(dirname "$0")"

# Создаем директорию для результатов
mkdir -p results
mkdir -p monitoring/grafana/dashboards
mkdir -p monitoring/grafana/datasources
mkdir -p monitoring/prometheus

# Создаем конфигурацию Prometheus если нужно
if [[ "$MONITORING" == "true" ]]; then
    echo "📊 Настройка мониторинга..."
    
    cat > monitoring/prometheus/prometheus.yml << 'EOF'
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'orders-service'
    static_configs:
      - targets: ['app:8000']
    metrics_path: '/metrics/prometheus'
    scrape_interval: 5s

  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']
EOF

    # Создаем dashboard для Grafana
    cat > monitoring/grafana/dashboards/orders-dashboard.json << 'EOF'
{
  "dashboard": {
    "title": "Orders Service Load Test Dashboard",
    "panels": [
      {
        "title": "HTTP Requests Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(orders_total[5m])",
            "legendFormat": "Orders/sec"
          }
        ]
      },
      {
        "title": "Response Time",
        "type": "graph", 
        "targets": [
          {
            "expr": "histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))",
            "legendFormat": "95th percentile"
          }
        ]
      }
    ]
  }
}
EOF

    cat > monitoring/grafana/datasources/prometheus.yml << 'EOF'
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    url: http://prometheus:9090
    access: proxy
    isDefault: true
EOF
fi

# Функция для запуска K6
run_k6_test() {
    echo "🚀 Запуск K6 нагрузочного теста..."
    
    # Запускаем базовую инфраструктуру
    docker compose -f docker-compose.load-test.yml up -d postgres redis app
    
    echo "⏳ Ожидание готовности сервисов..."
    sleep 30
    
    # Запускаем K6 тест
    if [[ "$MONITORING" == "true" ]]; then
        docker compose -f docker-compose.load-test.yml --profile k6 --profile monitoring up --abort-on-container-exit k6
    else
        docker compose -f docker-compose.load-test.yml --profile k6 up --abort-on-container-exit k6
    fi
    
    echo "✅ K6 тест завершен"
}

# Функция для запуска Locust
run_locust_test() {
    echo "🐝 Запуск Locust нагрузочного теста..."
    
    # Запускаем базовую инфраструктуру
    docker compose -f docker-compose.load-test.yml up -d postgres redis app
    
    echo "⏳ Ожидание готовности сервисов..."
    sleep 30
    
    case $MODE in
        "headless")
            echo "🎯 Locust headless режим"
            if [[ "$MONITORING" == "true" ]]; then
                docker compose -f docker-compose.load-test.yml --profile locust-headless --profile monitoring up --abort-on-container-exit locust-headless
            else
                docker compose -f docker-compose.load-test.yml --profile locust-headless up --abort-on-container-exit locust-headless
            fi
            ;;
            
        "distributed")
            echo "🔄 Locust распределенный режим"
            if [[ "$MONITORING" == "true" ]]; then
                docker compose -f docker-compose.load-test.yml --profile locust --profile monitoring up locust-master locust-worker-1 locust-worker-2
            else
                docker compose -f docker-compose.load-test.yml --profile locust up locust-master locust-worker-1 locust-worker-2
            fi
            echo ""
            echo "🌐 Locust Web UI доступен по адресу: http://localhost:8089"
            echo "👆 Откройте браузер и настройте параметры теста"
            echo "📊 Рекомендуемые настройки:"
            echo "   - Users: 100"
            echo "   - Spawn rate: 10"
            echo "   - Host: http://app:8000 (уже настроен)"
            echo ""
            echo "Нажмите Ctrl+C для остановки..."
            ;;
            
        "web")
            echo "🌐 Locust Web UI режим"
            if [[ "$MONITORING" == "true" ]]; then
                docker compose -f docker-compose.load-test.yml --profile locust --profile monitoring up locust-master
            else
                docker compose -f docker-compose.load-test.yml --profile locust up locust-master
            fi
            echo ""
            echo "🌐 Locust Web UI доступен по адресу: http://localhost:8089"
            echo "📊 Настройте параметры теста в браузере"
            echo ""
            echo "Нажмите Ctrl+C для остановки..."
            ;;
            
        *)
            echo "❌ Неизвестный режим для Locust: $MODE"
            echo "Доступные режимы: headless, distributed, web"
            exit 1
            ;;
    esac
    
    echo "✅ Locust тест завершен"
}

# Основная логика
case $TOOL in
    "k6")
        run_k6_test
        ;;
        
    "locust")
        run_locust_test
        ;;
        
    "both")
        echo "🔄 Последовательный запуск K6 и Locust"
        echo ""
        
        # Сначала K6
        run_k6_test
        
        echo ""
        echo "⏳ Пауза между тестами..."
        sleep 10
        
        # Затем Locust (только headless для автоматического режима)
        MODE="headless"
        run_locust_test
        ;;
        
    *)
        echo "❌ Неизвестный инструмент: $TOOL"
        echo "Доступные инструменты: k6, locust, both"
        echo "Используйте '$0 help' для справки"
        exit 1
        ;;
esac

# Показываем ссылки на мониторинг если включен
if [[ "$MONITORING" == "true" ]]; then
    echo ""
    echo "📊 Мониторинг доступен по адресам:"
    echo "   Grafana: http://localhost:3000 (admin/admin)"
    echo "   Prometheus: http://localhost:9090"
fi

echo ""
echo "📂 Результаты сохранены в директории results/"
echo ""
echo "🧹 Для очистки контейнеров выполните:"
echo "   docker compose -f docker-compose.load-test.yml down -v"
