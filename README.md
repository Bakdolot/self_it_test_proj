# Orders Service v2 — Reservation + Payments (Saga)

Сервис оформления заказов с резервом стока, оплатой через внешнюю платёжку и компенсирующими действиями.

## 🎯 Основные особенности

- **Идемпотентность**: POST /orders поддерживает Idempotency-Key
- **Конкурентный доступ**: Атомарное резервирование стока с блокировками
- **Outbox Pattern**: Надёжная доставка событий с ретраями
- **Rate Limiting**: Ограничение 5 запросов/мин через Redis
- **Webhook безопасность**: HMAC-подпись для платёжных уведомлений
- **Наблюдаемость**: Структурированные логи, метрики, трейсинг
- **Saga Pattern**: Компенсирующие действия при ошибках оплаты

## 🛠 Технологии

- **Python 3.11+**
- **FastAPI** (async) + Uvicorn
- **PostgreSQL** + SQLAlchemy 2.0 (async) + Alembic
- **Redis** для rate limiting и блокировок
- **Pydantic v2** для валидации
- **Docker** + docker-compose

## 📦 Установка и запуск

### Локальный запуск

1. **Клонирование и настройка**:
```bash
git clone <repository>
cd orders-service
cp .env.example .env
```

2. **Создание виртуального окружения**:
```bash
python3 -m venv venv
source venv/bin/activate  # На Windows: venv\Scripts\activate
pip install -r requirements.txt
```

3. **Запуск зависимостей** (PostgreSQL + Redis):
```bash
docker compose up postgres redis -d
```

4. **Миграции базы данных**:
```bash
alembic upgrade head
```

5. **Запуск приложения**:
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Docker Compose (Рекомендуется)

```bash
docker compose up -d
docker compose logs -f app  # Просмотр логов
docker compose down        # Остановка
```

## 🌐 API Endpoints

### Health & Metrics
- `GET /healthz` - Проверка здоровья
- `GET /metrics` - Метрики в JSON
- `GET /metrics/prometheus` - Метрики в формате Prometheus

### Admin API (требует `X-Admin-Key`)
- `POST /admin/products` - Создать продукт
- `PATCH /admin/products/{id}` - Обновить продукт

### Public API
- `GET /products` - Список продуктов (с фильтрами и пагинацией)
- `POST /orders` - Создать заказ (требует `Idempotency-Key`)
- `GET /orders/{id}` - Получить заказ
- `POST /orders/{id}/cancel` - Отменить заказ

### Payment Integration
- `POST /payments/callback` - Webhook от платёжной системы
- `POST /_fake_payments` - Фейковый платёжный эндпоинт

## 🔧 Переменные окружения

```bash
# База данных
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/orders_db

# Redis
REDIS_URL=redis://localhost:6379/0

# Безопасность
ADMIN_SECRET=super-secret-admin-key
PAYMENT_WEBHOOK_SECRET=payment-webhook-secret

# Rate Limiting
RATE_LIMIT_REQUESTS=5
RATE_LIMIT_WINDOW=60

# Логирование
LOG_LEVEL=INFO
ENVIRONMENT=development
```

## 📝 Примеры использования

### 1. Создание продукта (Admin)

```bash
curl -X POST "http://localhost:8000/admin/products" \\
  -H "X-Admin-Key: super-secret-admin-key" \\
  -H "Content-Type: application/json" \\
  -d '{
    "name": "iPhone 15",
    "price": "999.99",
    "stock": 10,
    "is_active": true
  }'
```

### 2. Просмотр продуктов

```bash
curl "http://localhost:8000/products/?is_active=true&limit=10"
```

### 3. Создание заказа

```bash
curl -X POST "http://localhost:8000/orders/" \\
  -H "Idempotency-Key: order-123-456" \\
  -H "Content-Type: application/json" \\
  -d '{
    "user_email": "user@example.com",
    "items": [
      {
        "product_id": "product-uuid-here",
        "quantity": 2
      }
    ]
  }'
```

### 4. Отмена заказа

```bash
curl -X POST "http://localhost:8000/orders/{order-id}/cancel" \\
  -H "Content-Type: application/json" \\
  -d '{"reason": "Customer request"}'
```

## 🧪 Тестирование

### Запуск тестов (Docker - рекомендуется)

```bash
# Полный запуск всех тестов с PostgreSQL + Redis
./scripts/run-tests.sh

# Локальный запуск тестов (если настроена тестовая среда)
./scripts/test-local.sh

# Ручной запуск через Docker Compose
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit
```

### Структура тестов

```
tests/
├── conftest.py          # Общие фикстуры (DB, клиент, данные)
├── test_products.py     # Тесты продуктов + cursor пагинация
├── test_orders.py       # Тесты заказов + идемпотентность
└── test_payments.py     # Тесты платежей + webhook'ов
```

### Ключевые интеграционные тесты

#### 📦 **Продукты**
- ✅ CRUD операции через Admin API
- ✅ **Cursor пагинация** (переход по страницам, сортировка)
- ✅ Фильтрация и поиск
- ✅ Резервирование/освобождение стока

#### 🛒 **Заказы**
- ✅ **Идемпотентность**: Повтор запроса с тем же ключом возвращает тот же заказ
- ✅ **Конкурентное резервирование**: Параллельные запросы на последний товар — один успех, другой 409
- ✅ Создание заказа с множественными товарами
- ✅ Отмена заказов с возвратом стока

#### 💳 **Платежи**
- ✅ **Вебхук платежей**: Success → paid, Failure → возврат стока + canceled
- ✅ HMAC подпись webhook'ов
- ✅ Обработка невалидных webhook'ов
- ✅ Fake payment endpoint для разработки

#### ⚡ **Система**
- ✅ **Rate Limiting**: Превышение лимита → 429 ошибка
- ✅ Health checks
- ✅ Метрики и наблюдаемость

### Результаты тестов

**25 passed, 1 warning** — 100% success rate

#### 🔍 **Новые cursor pagination тесты:**
- `test_cursor_pagination` — базовая пагинация
- `test_cursor_pagination_edge_cases` — обработка ошибок
- `test_cursor_pagination_different_sort_fields` — разные поля сортировки

### Тестовая инфраструктура

- **PostgreSQL** (порт 5433) для изоляции тестов
- **Redis** (порт 6380) для rate limiting тестов
- **Автоматическая очистка БД** между тестами
- **Docker изоляция** для воспроизводимости

## 📊 Генерация тестовых данных

### Быстрый старт

```bash
# Генерация 100 продуктов и заказов через API (рекомендуется)
./scripts/run_data_generation.sh python 100

# Генерация через SQL (быстрее для больших объемов)
./scripts/run_data_generation.sh sql 200

# Справка по использованию
./scripts/run_data_generation.sh help
```

### Что генерируется

- 🛍️ **Продукты**: Разнообразные названия (Electronics, Clothing, Books, etc.)
- 📦 **Заказы**: Реалистичные email, 1-3 товара в заказе
- 🔑 **Idempotency keys**: Для демонстрации идемпотентности
- 📤 **Outbox события**: Для тестирования обработки событий

Подробная документация: [`scripts/README.md`](scripts/README.md)

## 🏗 Архитектура

### Структура проекта

```
app/
├── core/           # Базовая конфигурация, логирование, исключения
├── db/             # Модели БД и подключение
├── repositories/   # Слой доступа к данным
├── services/       # Бизнес-логика
├── routers/        # API endpoints
├── schemas/        # Pydantic модели
├── workers/        # Фоновые воркеры
└── main.py         # Точка входа
```

### Паттерны и принципы

- **Repository Pattern**: Абстракция доступа к данным
- **Service Layer**: Бизнес-логика отделена от API
- **Outbox Pattern**: Гарантированная доставка событий
- **Saga Pattern**: Компенсирующие транзакции
- **Clean Architecture**: Слоистая архитектура

## ⚡ Производительность

### Конкурентность
- Async/await для всех I/O операций
- Пул соединений к БД
- SELECT FOR UPDATE для атомарного резервирования стока

### Масштабирование
- Cursor-based пагинация для больших данных
- Индексы БД на ключевые поля
- Redis для кэширования и rate limiting

### Мониторинг
- Структурированные логи с correlation ID
- Prometheus метрики
- Health checks для всех компонентов

## 🔒 Безопасность

- **HMAC подписи** для webhook'ов
- **Admin API** защищён секретным ключом
- **Rate limiting** против DDoS
- **SQL injection** защита через ORM
- **Input validation** через Pydantic

## 🚀 Развёртывание

```bash
docker build -t orders-service .
docker run -d -p 8000:8000 orders-service
```

## 📊 Мониторинг

### Prometheus метрики
- `orders_total` - Общее количество заказов
- `outbox_pending_total` - Необработанные события
- `worker_errors_total` - Ошибки воркера

### Логирование
```json
{
  "timestamp": "2024-01-15T10:30:45Z",
  "level": "INFO",
  "request_id": "req_123456",
  "user_email": "user@example.com",
  "order_id": "order_789",
  "message": "Order created successfully",
  "duration": 0.245
}
```

---

**Сценарий приёмки для демонстрации:**

1. Запустить `docker compose up -d`
2. Создать продукт через Admin API
3. Создать заказ с идемпотентностью
4. Проверить автоматическое резервирование стока
5. Дождаться webhook от платёжной системы
6. Проверить финальный статус заказа
7. Посмотреть метрики в `/metrics`
