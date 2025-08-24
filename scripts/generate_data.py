#!/usr/bin/env python3
"""
Скрипт для генерации тестовых данных через API
Заполняет базу данных тестовыми продуктами и заказами
"""

import asyncio
import random
import uuid
from typing import Any

import httpx

# Конфигурация
BASE_URL = "http://localhost:8000"
ADMIN_KEY = "super-secret-admin-key"
NUM_PRODUCTS = 100
NUM_ORDERS = 100

# Категории продуктов для разнообразия
PRODUCT_CATEGORIES = [
    "Electronics",
    "Clothing",
    "Books",
    "Home & Garden",
    "Sports",
    "Beauty",
    "Toys",
    "Automotive",
    "Health",
    "Food",
]

# Имена продуктов
PRODUCT_NAMES = [
    "Smartphone",
    "Laptop",
    "Headphones",
    "Camera",
    "Tablet",
    "T-Shirt",
    "Jeans",
    "Shoes",
    "Jacket",
    "Dress",
    "Novel",
    "Textbook",
    "Magazine",
    "Comic",
    "Dictionary",
    "Chair",
    "Table",
    "Lamp",
    "Plant",
    "Tool",
    "Ball",
    "Racket",
    "Bike",
    "Gym Equipment",
    "Running Shoes",
    "Shampoo",
    "Perfume",
    "Makeup",
    "Skincare",
    "Hairbrush",
    "Puzzle",
    "Board Game",
    "Doll",
    "Car Toy",
    "Building Blocks",
    "Oil Filter",
    "Brake Pads",
    "Tire",
    "Battery",
    "Windshield Wipers",
    "Vitamins",
    "Medicine",
    "Bandage",
    "Thermometer",
    "First Aid Kit",
    "Coffee",
    "Tea",
    "Snacks",
    "Candy",
    "Beverages",
]

# Фамилии для генерации email'ов
LAST_NAMES = [
    "Smith",
    "Johnson",
    "Williams",
    "Brown",
    "Jones",
    "Garcia",
    "Miller",
    "Davis",
    "Rodriguez",
    "Martinez",
    "Hernandez",
    "Lopez",
    "Gonzalez",
    "Wilson",
    "Anderson",
    "Thomas",
    "Taylor",
    "Moore",
    "Jackson",
    "Martin",
]

# Имена для генерации email'ов
FIRST_NAMES = [
    "James",
    "Mary",
    "John",
    "Patricia",
    "Robert",
    "Jennifer",
    "Michael",
    "Linda",
    "William",
    "Elizabeth",
    "David",
    "Barbara",
    "Richard",
    "Susan",
    "Joseph",
    "Jessica",
    "Thomas",
    "Sarah",
    "Christopher",
    "Karen",
]


class DataGenerator:
    def __init__(self, base_url: str, admin_key: str):
        self.base_url = base_url
        self.admin_key = admin_key
        self.client = httpx.AsyncClient(timeout=30.0)
        self.products: list[dict[str, Any]] = []
        self.orders: list[dict[str, Any]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()

    def generate_product_name(self) -> str:
        """Генерирует случайное имя продукта"""
        category = random.choice(PRODUCT_CATEGORIES)
        name = random.choice(PRODUCT_NAMES)
        variant = random.choice(
            ["Pro", "Premium", "Basic", "Deluxe", "Standard", "Elite"]
        )
        return f"{name} {variant} - {category}"

    def generate_email(self) -> str:
        """Генерирует случайный email"""
        first_name = random.choice(FIRST_NAMES).lower()
        last_name = random.choice(LAST_NAMES).lower()
        number = random.randint(1, 999)
        domains = [
            "gmail.com",
            "yahoo.com",
            "hotmail.com",
            "outlook.com",
            "example.com",
        ]
        domain = random.choice(domains)
        return f"{first_name}.{last_name}{number}@{domain}"

    async def create_product(self, product_data: dict[str, Any]) -> dict[str, Any]:
        """Создает продукт через API"""
        headers = {"X-Admin-Key": self.admin_key}
        response = await self.client.post(
            f"{self.base_url}/admin/products", json=product_data, headers=headers
        )
        response.raise_for_status()
        return response.json()

    async def create_order(self, order_data: dict[str, Any]) -> dict[str, Any]:
        """Создает заказ через API"""
        headers = {"Idempotency-Key": f"gen_{uuid.uuid4()}"}
        response = await self.client.post(
            f"{self.base_url}/orders/", json=order_data, headers=headers
        )
        response.raise_for_status()
        return response.json()

    async def generate_products(self, count: int) -> list[dict[str, Any]]:
        """Генерирует указанное количество продуктов"""
        print(f"🛍️  Генерация {count} продуктов...")

        products = []
        for i in range(count):
            product_data = {
                "name": self.generate_product_name(),
                "price": round(random.uniform(10.0, 1000.0), 2),
                "stock": random.randint(1, 100),
                "is_active": random.random() > 0.1,  # 90% активных
            }

            try:
                product = await self.create_product(product_data)
                products.append(product)

                if (i + 1) % 10 == 0:
                    print(f"   ✅ Создано {i + 1}/{count} продуктов")

            except Exception as e:
                print(f"   ❌ Ошибка создания продукта {i + 1}: {e}")

        print(f"✅ Готово! Создано {len(products)} продуктов")
        return products

    async def generate_orders(self, count: int) -> list[dict[str, Any]]:
        """Генерирует указанное количество заказов"""
        print(f"📦 Генерация {count} заказов...")

        if not self.products:
            print("❌ Нет доступных продуктов для создания заказов")
            return []

        orders = []
        for i in range(count):
            # Выбираем случайные активные продукты
            active_products = [p for p in self.products if p.get("is_active", True)]
            if not active_products:
                print("❌ Нет активных продуктов")
                break

            # Создаем 1-3 позиции в заказе
            num_items = random.randint(1, min(3, len(active_products)))
            selected_products = random.sample(active_products, num_items)

            order_items = []
            for product in selected_products:
                quantity = random.randint(1, min(5, product.get("stock", 1)))
                order_items.append({"product_id": product["id"], "quantity": quantity})

            order_data = {"user_email": self.generate_email(), "items": order_items}

            try:
                order = await self.create_order(order_data)
                orders.append(order)

                if (i + 1) % 10 == 0:
                    print(f"   ✅ Создано {i + 1}/{count} заказов")

            except Exception as e:
                print(f"   ❌ Ошибка создания заказа {i + 1}: {e}")

        print(f"✅ Готово! Создано {len(orders)} заказов")
        return orders

    async def get_statistics(self) -> dict[str, Any]:
        """Получает статистику по базе данных"""
        try:
            # Получаем количество продуктов
            response = await self.client.get(f"{self.base_url}/products/")
            response.raise_for_status()
            products_data = response.json()

            # Получаем количество заказов (примерно)
            response = await self.client.get(f"{self.base_url}/orders/")
            response.raise_for_status()
            orders_data = response.json()

            return {
                "products": len(products_data.get("items", [])),
                "orders": len(orders_data.get("items", [])),
                "total_products_value": sum(
                    p.get("price", 0) * p.get("stock", 0)
                    for p in products_data.get("items", [])
                ),
                "total_orders_value": sum(
                    o.get("items_total", 0) for o in orders_data.get("items", [])
                ),
            }
        except Exception as e:
            print(f"❌ Ошибка получения статистики: {e}")
            return {}


async def main():
    """Основная функция"""
    print("🚀 Запуск генератора тестовых данных")
    print("=" * 50)

    async with DataGenerator(BASE_URL, ADMIN_KEY) as generator:
        # Проверяем доступность API
        try:
            response = await generator.client.get(f"{BASE_URL}/healthz")
            response.raise_for_status()
            print("✅ API доступен")
        except Exception as e:
            print(f"❌ API недоступен: {e}")
            print("Убедитесь, что сервер запущен на http://localhost:8000")
            return

        # Получаем текущую статистику
        print("\n📊 Текущая статистика:")
        stats = await generator.get_statistics()
        for key, value in stats.items():
            print(f"   {key}: {value}")

        # Генерируем продукты
        print(f"\n🛍️  Генерация {NUM_PRODUCTS} продуктов...")
        generator.products = await generator.generate_products(NUM_PRODUCTS)

        # Генерируем заказы
        print(f"\n📦 Генерация {NUM_ORDERS} заказов...")
        generator.orders = await generator.generate_orders(NUM_ORDERS)

        # Финальная статистика
        print("\n📊 Финальная статистика:")
        final_stats = await generator.get_statistics()
        for key, value in final_stats.items():
            print(f"   {key}: {value}")

        print("\n✅ Генерация данных завершена!")


if __name__ == "__main__":
    asyncio.run(main())
