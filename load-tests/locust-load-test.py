#!/usr/bin/env python3
"""
Locust Load Test Script для Orders Service
Тестирует 100 RPS с различными сценариями
"""

import json
import logging
import random
import time
from typing import Any

from locust import HttpUser, between, events, task

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Конфигурация
ADMIN_KEY = "super-secret-admin-key"
BASE_URL = "http://localhost:8000"

# Глобальные переменные для тестовых данных
test_products: list[dict[str, Any]] = []
product_creation_completed = False

class OrdersServiceUser(HttpUser):
    """
    Пользователь для нагрузочного тестирования Orders Service
    """

    # Время ожидания между запросами (0.5-2 секунды)
    wait_time = between(0.5, 2.0)

    def on_start(self):
        """Инициализация пользователя"""
        self.admin_headers = {
            'Content-Type': 'application/json',
            'X-Admin-Key': ADMIN_KEY
        }
        self.headers = {
            'Content-Type': 'application/json'
        }

        # Ждем создания тестовых продуктов
        self.wait_for_test_data()

    def wait_for_test_data(self):
        """Ждет создания тестовых продуктов"""
        global product_creation_completed
        while not product_creation_completed:
            time.sleep(0.1)

    @task(40)  # 40% запросов
    def browse_products(self):
        """Просмотр списка продуктов с различными параметрами"""
        params = {
            'limit': random.randint(10, 30),
            'is_active': 'true',
            'sort_by': random.choice(['name', 'price', 'created_at']),
            'sort_order': random.choice(['asc', 'desc'])
        }

        # Добавляем поиск в 30% случаев
        if random.random() < 0.3:
            params['q'] = random.choice(['Test', 'Product', 'Load'])

        with self.client.get(
            "/products/",
            params=params,
            headers=self.headers,
            catch_response=True,
            name="browse_products"
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if 'items' in data and len(data['items']) >= 0:
                        response.success()
                    else:
                        response.failure(f"Invalid response format: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"HTTP {response.status_code}")

    @task(30)  # 30% запросов
    def create_order(self):
        """Создание заказа с 1-3 товарами"""
        global test_products

        if not test_products:
            return

        # Выбираем 1-3 случайных продукта
        num_items = random.randint(1, 3)
        selected_products = random.sample(test_products, min(num_items, len(test_products)))

        order_items = []
        for product in selected_products:
            order_items.append({
                'product_id': product['id'],
                'quantity': random.randint(1, 3)
            })

        order_data = {
            'user_email': f'loadtest{random.randint(1, 10000)}@example.com',
            'items': order_items
        }

        # Генерируем уникальный ключ идемпотентности
        idempotency_key = f'load-test-{int(time.time() * 1000)}-{random.randint(1000, 9999)}'

        headers_with_key = {
            **self.headers,
            'Idempotency-Key': idempotency_key
        }

        with self.client.post(
            "/orders/",
            json=order_data,
            headers=headers_with_key,
            catch_response=True,
            name="create_order"
        ) as response:
            if response.status_code == 201:
                try:
                    data = response.json()
                    if 'id' in data and 'status' in data:
                        response.success()
                    else:
                        response.failure(f"Invalid order response: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            elif response.status_code == 409:
                # Insufficient stock - это ожидаемая ошибка при высокой нагрузке
                response.success()
            elif response.status_code == 429:
                # Rate limiting - тоже ожидаемо при 100+ RPS
                response.failure("Rate limited")
            else:
                response.failure(f"HTTP {response.status_code}: {response.text}")

    @task(15)  # 15% запросов
    def check_health(self):
        """Проверка здоровья сервиса"""
        with self.client.get(
            "/healthz",
            headers=self.headers,
            catch_response=True,
            name="health_check"
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get('status') == 'healthy':
                        response.success()
                    else:
                        response.failure(f"Service unhealthy: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"HTTP {response.status_code}")

    @task(10)  # 10% запросов
    def view_metrics(self):
        """Просмотр метрик"""
        with self.client.get(
            "/metrics",
            headers=self.headers,
            catch_response=True,
            name="view_metrics"
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if isinstance(data, dict):
                        response.success()
                    else:
                        response.failure(f"Invalid metrics format: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"HTTP {response.status_code}")

    @task(5)   # 5% запросов
    def cursor_pagination_test(self):
        """Тестирование cursor пагинации"""
        # Первая страница
        with self.client.get(
            "/products/",
            params={'limit': 5, 'sort_by': 'created_at'},
            headers=self.headers,
            catch_response=True,
            name="cursor_pagination"
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if 'cursor' in data and data['cursor']:
                        # Вторая страница с cursor
                        self.client.get(
                            "/products/",
                            params={
                                'limit': 5,
                                'sort_by': 'created_at',
                                'cursor': data['cursor']
                            },
                            headers=self.headers,
                            name="cursor_pagination_next"
                        )
                    response.success()
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"HTTP {response.status_code}")


class AdminUser(HttpUser):
    """
    Администратор для создания тестовых продуктов
    Запускается только один раз в начале теста
    """

    weight = 0  # Не участвует в основной нагрузке

    def on_start(self):
        """Создает тестовые продукты перед основной нагрузкой"""
        global test_products, product_creation_completed

        if product_creation_completed:
            return

        logger.info("🚀 Создание тестовых продуктов...")

        admin_headers = {
            'Content-Type': 'application/json',
            'X-Admin-Key': ADMIN_KEY
        }

        products = []
        for i in range(1, 21):  # Создаем 20 продуктов
            product_data = {
                'name': f'Load Test Product {i}',
                'price': round(random.uniform(10.0, 1000.0), 2),
                'stock': 1000,  # Большой запас для нагрузочного теста
                'is_active': True
            }

            response = self.client.post(
                "/admin/products",
                json=product_data,
                headers=admin_headers
            )

            if response.status_code == 201:
                products.append(response.json())
                logger.info(f"✅ Создан продукт {i}/20")
            else:
                logger.error(f"❌ Ошибка создания продукта {i}: {response.status_code}")

        test_products = products
        product_creation_completed = True
        logger.info(f"🎯 Создано {len(products)} тестовых продуктов")

        # Останавливаем этого пользователя
        self.stop(force=True)


# События Locust
@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Обработчик старта теста"""
    logger.info("🚀 Запуск нагрузочного теста Orders Service")
    logger.info("📊 Целевая нагрузка: 100 RPS")
    logger.info(f"🎯 URL: {BASE_URL}")


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Обработчик завершения теста"""
    global test_products

    logger.info("🏁 Нагрузочный тест завершен")
    logger.info(f"📊 Создано тестовых продуктов: {len(test_products)}")

    # Получаем статистику
    stats = environment.stats
    logger.info("📈 Итоговая статистика:")

    for name, stat in stats.entries.items():
        if isinstance(name, tuple):
            continue
        logger.info(f"   {name}: {stat.num_requests} requests, "
                   f"avg: {stat.avg_response_time:.2f}ms, "
                   f"errors: {stat.num_failures}")


@events.request_success.add_listener
def on_request_success(request_type, name, response_time, response_length, **kwargs):
    """Обработчик успешных запросов"""
    if response_time > 1000:  # > 1 секунды
        logger.warning(f"⚠️ Медленный запрос {name}: {response_time:.2f}ms")


@events.request_failure.add_listener
def on_request_failure(request_type, name, response_time, response_length, exception, **kwargs):
    """Обработчик неудачных запросов"""
    logger.error(f"❌ Ошибка {name}: {exception}")


# Конфигурация для различных сценариев нагрузки
class ConstantLoadUser(OrdersServiceUser):
    """Постоянная нагрузка 100 RPS"""
    wait_time = between(0.1, 0.2)  # Более частые запросы


class BurstLoadUser(OrdersServiceUser):
    """Пиковая нагрузка с быстрыми запросами"""
    wait_time = between(0.05, 0.1)  # Очень частые запросы


class NormalLoadUser(OrdersServiceUser):
    """Обычная нагрузка с реалистичными паузами"""
    wait_time = between(1.0, 3.0)  # Реалистичные паузы пользователей


# Для запуска с определенным профилем:
# locust -f locust-load-test.py --host=http://localhost:8000 ConstantLoadUser
