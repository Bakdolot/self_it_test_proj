# 📊 Генерация тестовых данных

Этот каталог содержит скрипты для генерации тестовых данных в базе данных.

## 🚀 Быстрый старт

### 1. Python генератор (рекомендуется)
```bash
# Генерация 100 продуктов и заказов через API
./scripts/run_data_generation.sh python 100

# Или напрямую
python3 scripts/generate_data.py
```

### 2. SQL генератор
```bash
# Генерация через SQL скрипт
./scripts/run_data_generation.sh sql 100

# Или напрямую в PostgreSQL
docker-compose exec postgres psql -U orders_user -d orders_db -f /app/scripts/generate_test_data.sql
```

## 📁 Файлы

### `generate_data.py`
**Python скрипт для генерации через API**
- ✅ Создает продукты через Admin API
- ✅ Создает заказы через Public API  
- ✅ Использует идемпотентность
- ✅ Генерирует реалистичные данные
- ✅ Показывает прогресс и статистику

**Особенности:**
- Разнообразные имена продуктов (Electronics, Clothing, Books, etc.)
- Реалистичные email адреса
- Случайные цены и количество stock
- 1-3 товара в заказе
- 90% активных продуктов

### `generate_test_data.sql`
**SQL скрипт для прямой генерации в БД**
- ✅ Быстрая генерация больших объемов
- ✅ Создает все связанные таблицы
- ✅ Генерирует outbox события
- ✅ Создает idempotency keys

**Генерирует:**
- 100 продуктов с разными ценами и stock
- 100 заказов с разными статусами
- Order items для каждого заказа
- Idempotency keys для некоторых заказов
- Outbox события для обработки

### `run_data_generation.sh`
**Удобный bash скрипт**
- ✅ Проверяет доступность сервисов
- ✅ Поддерживает оба метода генерации
- ✅ Показывает справку по использованию

## 🎯 Использование

### Предварительные требования
1. Запущенный сервер: `docker-compose up -d`
2. Выполненные миграции: `alembic upgrade head`

### Команды

```bash
# Справка
./scripts/run_data_generation.sh help

# Python генератор (по умолчанию)
./scripts/run_data_generation.sh python 50

# SQL генератор
./scripts/run_data_generation.sh sql 200

# Большой объем данных
./scripts/run_data_generation.sh sql 1000
```

## 📊 Результат

После генерации у вас будет:

### Продукты
- Разнообразные названия (Smartphone Pro - Electronics, etc.)
- Цены от $10 до $1000
- Stock от 1 до 100
- 90% активных продуктов

### Заказы  
- Реалистичные email адреса
- Разные статусы (created, reserved, paid, shipped, delivered, canceled)
- 1-3 товара в заказе
- Связанные order_items

### Дополнительные данные
- Idempotency keys для идемпотентности
- Outbox события для обработки
- Payment IDs для некоторых заказов

## 🔍 Проверка результатов

```bash
# API документация
open http://localhost:8000/docs

# Список продуктов
curl http://localhost:8000/products/

# Список заказов  
curl http://localhost:8000/orders/

# Статистика через API
curl http://localhost:8000/healthz
```

## ⚙️ Настройка

### Изменение количества данных
В `generate_data.py`:
```python
NUM_PRODUCTS = 100  # Количество продуктов
NUM_ORDERS = 100    # Количество заказов
```

### Изменение диапазонов
```python
# Цены продуктов
"price": round(random.uniform(10.0, 1000.0), 2)

# Количество stock
"stock": random.randint(1, 100)

# Количество товаров в заказе
num_items = random.randint(1, min(3, len(active_products)))
```

## 🚨 Важные замечания

1. **Очистка данных**: SQL скрипт содержит закомментированные TRUNCATE команды
2. **Идемпотентность**: Python скрипт использует уникальные ключи для каждого заказа
3. **Производительность**: SQL генератор быстрее для больших объемов
4. **API ограничения**: Python генератор учитывает rate limiting

## 🎪 Примеры использования

### Демонстрация API
```bash
# Генерируем 50 продуктов и заказов
./scripts/run_data_generation.sh python 50

# Открываем Swagger UI
open http://localhost:8000/docs
```

### Тестирование производительности
```bash
# Генерируем 1000 записей через SQL
./scripts/run_data_generation.sh sql 1000

# Тестируем API с большим объемом данных
curl "http://localhost:8000/products/?limit=100"
```

### Разработка
```bash
# Быстрая генерация для разработки
./scripts/run_data_generation.sh python 20

# Проверяем работу фильтров
curl "http://localhost:8000/products/?is_active=true&limit=10"
```
