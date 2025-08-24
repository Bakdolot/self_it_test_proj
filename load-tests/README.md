# 🚀 Нагрузочное тестирование Orders Service

Комплексная система нагрузочного тестирования для проверки производительности Orders Service при высокой нагрузке (100+ RPS).

## 🛠 Инструменты

### 📊 **K6** - Современный инструмент нагрузочного тестирования
- ✅ Высокая производительность
- ✅ JavaScript-подобный синтаксис
- ✅ Отличная интеграция с CI/CD
- ✅ Подробная статистика

### 🐝 **Locust** - Python-based нагрузочное тестирование
- ✅ Простота написания сценариев на Python
- ✅ Web UI для мониторинга в реальном времени
- ✅ Распределенное тестирование
- ✅ Гибкие сценарии пользователей

## 🚀 Быстрый старт

### 1. Локальный запуск

```bash
# K6 тестирование
./run-k6-test.sh main           # 100 RPS на 5 минут
./run-k6-test.sh stress         # 200 RPS на 2 минуты
./run-k6-test.sh smoke          # 10 RPS на 1 минуту

# Locust тестирование
./run-locust-test.sh web        # Web UI на http://localhost:8089
./run-locust-test.sh headless 100 10 5m  # 100 пользователей, 5 минут
./run-locust-test.sh stress     # Стресс-тест
```

### 2. Docker-based запуск

```bash
# K6 в Docker
./run-docker-load-test.sh k6

# Locust в Docker
./run-docker-load-test.sh locust headless
./run-docker-load-test.sh locust distributed
./run-docker-load-test.sh locust web

# С мониторингом (Grafana + Prometheus)
./run-docker-load-test.sh locust web true
```

## 📋 Тестовые сценарии

### 🎯 **Основные сценарии** (оба инструмента)

1. **Просмотр продуктов** (40% трафика)
   - Список продуктов с фильтрами
   - Cursor пагинация
   - Поиск по названию
   - Различные параметры сортировки

2. **Создание заказов** (30% трафика)
   - 1-3 товара в заказе
   - Идемпотентность запросов
   - Резервирование стока
   - Обработка ошибок нехватки товаров

3. **Health checks** (15% трафика)
   - Проверка `/healthz`
   - Мониторинг доступности

4. **Просмотр метрик** (10% трафика)
   - Получение метрик из `/metrics`
   - Мониторинг производительности

5. **Cursor пагинация** (5% трафика)
   - Тестирование cursor-based навигации
   - Различные поля сортировки

### 📊 **Профили нагрузки**

#### K6 профили:
- **main**: 100 RPS на 5 минут
- **ramp**: Плавное нарастание до 100 RPS
- **stress**: 200 RPS на 2 минуты  
- **smoke**: 10 RPS на 1 минуту
- **spike**: Резкие скачки нагрузки

#### Locust профили:
- **headless**: Автоматический режим
- **web**: Web UI для интерактивного тестирования
- **distributed**: Распределенная нагрузка с несколькими worker'ами
- **stress**: Высокая нагрузка с увеличенными параметрами

## 🔧 Конфигурация

### Переменные окружения

```bash
# Базовая конфигурация
BASE_URL=http://localhost:8000      # URL тестируемого API
ADMIN_KEY=super-secret-admin-key    # Ключ администратора

# K6 специфичные
K6_VUS=100                          # Количество виртуальных пользователей
K6_DURATION=5m                      # Длительность теста

# Locust специфичные  
LOCUST_USERS=100                    # Количество пользователей
LOCUST_SPAWN_RATE=10                # Скорость добавления пользователей/сек
LOCUST_RUN_TIME=5m                  # Время выполнения
```

### Пороговые значения (Thresholds)

#### K6 thresholds:
```javascript
thresholds: {
    http_req_duration: ['p(95)<500'],     // 95% запросов < 500ms
    http_req_failed: ['rate<0.05'],       // < 5% ошибок
    order_creation_duration: ['p(90)<1000'] // 90% заказов < 1s
}
```

#### Locust ожидания:
- **Response time**: p95 < 500ms
- **Error rate**: < 5%
- **Order creation**: p90 < 1s
- **Health checks**: 100% success

## 📁 Структура файлов

```
load-tests/
├── k6-load-test.js              # K6 тестовый скрипт
├── locust-load-test.py          # Locust тестовый скрипт
├── run-k6-test.sh               # Запуск K6 локально
├── run-locust-test.sh           # Запуск Locust локально
├── run-docker-load-test.sh      # Запуск через Docker
├── docker-compose.load-test.yml # Docker Compose конфигурация
├── results/                     # Результаты тестов
├── monitoring/                  # Конфигурация мониторинга
│   ├── grafana/
│   └── prometheus/
└── README.md                    # Эта документация
```

## 📊 Анализ результатов

### K6 результаты

```bash
# JSON отчеты
ls results/k6-*.json

# Конвертация в CSV
k6 convert --output csv results/k6-main-*.json

# Основные метрики
- http_req_duration: время ответа
- http_req_rate: RPS
- http_req_failed: процент ошибок
- vus: активные виртуальные пользователи
```

### Locust результаты

```bash
# HTML отчеты
ls results/locust-*-report.html

# CSV данные
ls results/locust-*-stats*.csv

# Логи
ls results/locust-*.log
```

### 📈 **Графики и метрики**

#### K6 метрики:
- **Response Time Distribution**: p50, p90, p95, p99
- **Request Rate**: RPS в течение времени
- **Error Rate**: Процент неудачных запросов
- **Custom metrics**: Order creation time, product list time

#### Locust метрики:
- **Response Times**: График времени ответа
- **Requests per Second**: RPS в реальном времени
- **Number of Users**: Количество активных пользователей
- **Failures**: Детализация ошибок

## 🐳 Docker окружение

### Сервисы в docker-compose.load-test.yml:

1. **app**: Orders Service (основное приложение)
2. **postgres**: База данных
3. **redis**: Кэш и rate limiting
4. **k6**: K6 нагрузочные тесты
5. **locust-master**: Locust мастер
6. **locust-worker-1/2**: Locust воркеры
7. **locust-headless**: Locust без UI
8. **grafana**: Мониторинг (опционально)
9. **prometheus**: Сбор метрик (опционально)

### Docker profiles:

```bash
# Только K6
docker compose --profile k6 up

# Распределенный Locust
docker compose --profile locust up

# Locust headless
docker compose --profile locust-headless up

# С мониторингом
docker compose --profile locust --profile monitoring up
```

## 🔍 Мониторинг и наблюдаемость

### Grafana Dashboard (опционально)
- **URL**: http://localhost:3000
- **Credentials**: admin/admin
- **Dashboards**: Orders Service metrics

### Prometheus (опционально)
- **URL**: http://localhost:9090
- **Метрики**: Custom application metrics

### Realtime мониторинг

```bash
# Логи приложения
docker compose -f docker-compose.load-test.yml logs -f app

# Метрики в реальном времени
curl http://localhost:8000/metrics

# Health status
curl http://localhost:8000/healthz
```

## 🎯 Рекомендации по тестированию

### 📋 **План тестирования**

1. **Smoke Test** (Проверка работоспособности)
   ```bash
   ./run-k6-test.sh smoke
   # Или
   ./run-locust-test.sh smoke
   ```

2. **Load Test** (Нормальная нагрузка)
   ```bash
   ./run-k6-test.sh main
   # Или  
   ./run-locust-test.sh headless 100 10 5m
   ```

3. **Stress Test** (Повышенная нагрузка)
   ```bash
   ./run-k6-test.sh stress
   # Или
   ./run-locust-test.sh stress
   ```

4. **Spike Test** (Пиковая нагрузка)
   ```bash
   ./run-k6-test.sh spike
   ```

### 🎯 **Критерии успеха**

#### ✅ **Performance targets:**
- **Response Time**: p95 < 500ms
- **Throughput**: 100+ RPS устойчиво
- **Error Rate**: < 1% при нормальной нагрузке, < 5% при стрессе
- **Availability**: 99.9%+ uptime

#### ✅ **Business targets:**
- **Order Creation**: p90 < 1s
- **Product Listing**: p95 < 200ms  
- **Stock Reservation**: Без гонок состояний
- **Idempotency**: 100% корректная обработка

### 🚨 **Troubleshooting**

#### Частые проблемы:

1. **Rate Limiting** (429 ошибки)
   - Ожидаемо при > 100 RPS
   - Проверить настройки Redis
   - Увеличить лимиты для тестов

2. **Database Connection Pool**
   - Увеличить `pool_size` в настройках SQLAlchemy
   - Мониторить connection count

3. **Insufficient Stock** (409 ошибки)
   - Ожидаемо при высокой нагрузке
   - Проверить начальный stock продуктов
   - Создать больше тестовых продуктов

4. **Memory/CPU Usage**
   - Мониторить через `docker stats`
   - Увеличить ресурсы контейнера
   - Оптимизировать запросы к БД

## 🔧 Настройка перед тестированием

### 1. Подготовка данных

```bash
# Генерация тестовых продуктов
./scripts/run_data_generation.sh python 100

# Или через SQL
./scripts/run_data_generation.sh sql 500
```

### 2. Настройка окружения

```bash
# Запуск основного сервиса
docker compose up -d

# Проверка готовности
curl http://localhost:8000/healthz

# Создание тестовых продуктов (автоматически в скриптах)
```

### 3. Выбор инструмента

**Используйте K6 если:**
- Нужна высокая производительность тестов
- Важна интеграция с CI/CD
- Требуется детальная статистика

**Используйте Locust если:**
- Нужен интерактивный мониторинг
- Сложные пользовательские сценарии
- Распределенное тестирование

---

## 🎉 Примеры использования

### Пример 1: Быстрая проверка производительности

```bash
# 1. Запуск сервиса
docker compose up -d

# 2. Smoke test
./run-k6-test.sh smoke

# 3. Основной тест
./run-locust-test.sh headless 50 5 2m
```

### Пример 2: Комплексное тестирование

```bash
# 1. Полный Docker setup с мониторингом
./run-docker-load-test.sh locust distributed true

# 2. Открыть Locust UI: http://localhost:8089
# 3. Настроить: 100 users, 10 spawn rate
# 4. Открыть Grafana: http://localhost:3000
# 5. Мониторить метрики в реальном времени
```

### Пример 3: CI/CD интеграция

```bash
# Автоматический headless тест
./run-docker-load-test.sh k6
# Или
./run-docker-load-test.sh locust headless

# Проверка результатов
if [ $? -eq 0 ]; then
    echo "✅ Load test passed"
else  
    echo "❌ Load test failed"
    exit 1
fi
```

---

**🎯 Готово к production нагрузочному тестированию! 🚀**
