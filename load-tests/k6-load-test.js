/**
 * K6 Load Test Script для Orders Service
 * Тестирует 100 RPS с различными сценариями
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend, Counter } from 'k6/metrics';

// Кастомные метрики
const errorRate = new Rate('errors');
const orderCreationTime = new Trend('order_creation_duration');
const productListTime = new Trend('product_list_duration');
const successfulOrders = new Counter('successful_orders');
const failedOrders = new Counter('failed_orders');

// Конфигурация нагрузки
export const options = {
    scenarios: {
        // Основной сценарий - 100 RPS на 5 минут
        main_load: {
            executor: 'constant-arrival-rate',
            rate: 100, // 100 requests per second
            timeUnit: '1s',
            duration: '5m',
            preAllocatedVUs: 50,
            maxVUs: 200,
        },
        // Рамп-ап сценарий для плавного нарастания нагрузки
        ramp_up: {
            executor: 'ramping-arrival-rate',
            startRate: 10,
            timeUnit: '1s',
            preAllocatedVUs: 20,
            maxVUs: 100,
            stages: [
                { duration: '1m', target: 50 }, // 50 RPS за 1 минуту
                { duration: '2m', target: 100 }, // 100 RPS за 2 минуты
                { duration: '2m', target: 100 }, // держим 100 RPS 2 минуты
                { duration: '1m', target: 0 },   // плавно снижаем до 0
            ],
            startTime: '0s',
        },
        // Стресс-тест с пиковой нагрузкой
        stress_test: {
            executor: 'constant-arrival-rate',
            rate: 200, // 200 RPS на 2 минуты
            timeUnit: '1s',
            duration: '2m',
            preAllocatedVUs: 100,
            maxVUs: 300,
            startTime: '6m', // начинаем после основной нагрузки
        }
    },
    thresholds: {
        http_req_duration: ['p(95)<500'], // 95% запросов должны быть быстрее 500ms
        http_req_failed: ['rate<0.05'],   // Менее 5% ошибок
        errors: ['rate<0.05'],
        order_creation_duration: ['p(90)<1000'], // 90% заказов создаются быстрее 1s
        product_list_duration: ['p(95)<200'],    // 95% списков продуктов быстрее 200ms
    },
};

// Базовый URL API
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const ADMIN_KEY = __ENV.ADMIN_KEY || 'super-secret-admin-key';

// Заголовки для запросов
const headers = {
    'Content-Type': 'application/json',
};

const adminHeaders = {
    'Content-Type': 'application/json',
    'X-Admin-Key': ADMIN_KEY,
};

// Пул тестовых продуктов (будут созданы в setup)
let testProducts = [];

// Setup - создаем тестовые продукты перед нагрузкой
export function setup() {
    console.log('🚀 Подготовка тестовых данных...');
    
    const products = [];
    
    // Создаем 20 тестовых продуктов
    for (let i = 1; i <= 20; i++) {
        const productData = {
            name: `Load Test Product ${i}`,
            price: Math.floor(Math.random() * 1000) + 10,
            stock: 1000, // Большой сток для нагрузочного теста
            is_active: true
        };
        
        const response = http.post(
            `${BASE_URL}/admin/products`,
            JSON.stringify(productData),
            { headers: adminHeaders }
        );
        
        if (response.status === 201) {
            products.push(response.json());
            console.log(`✅ Создан продукт ${i}/20`);
        } else {
            console.error(`❌ Ошибка создания продукта ${i}: ${response.status}`);
        }
    }
    
    console.log(`🎯 Подготовлено ${products.length} продуктов для нагрузочного теста`);
    return { products: products };
}

// Главная функция нагрузки
export default function(data) {
    if (!data || !data.products || data.products.length === 0) {
        console.error('❌ Нет тестовых продуктов для нагрузки');
        return;
    }
    
    testProducts = data.products;
    
    // Выбираем случайный сценарий для каждого VU
    const scenarios = [
        'browse_products',
        'create_order', 
        'view_health',
        'browse_and_order'
    ];
    
    const scenario = scenarios[Math.floor(Math.random() * scenarios.length)];
    
    switch (scenario) {
        case 'browse_products':
            browseProducts();
            break;
        case 'create_order':
            createOrder();
            break;
        case 'view_health':
            checkHealth();
            break;
        case 'browse_and_order':
            browseAndOrder();
            break;
    }
    
    // Небольшая пауза между запросами
    sleep(Math.random() * 0.5);
}

// Сценарий: Просмотр списка продуктов
function browseProducts() {
    const params = new URLSearchParams({
        limit: Math.floor(Math.random() * 20) + 10, // 10-30 продуктов
        is_active: 'true',
        sort_by: ['name', 'price', 'created_at'][Math.floor(Math.random() * 3)],
        sort_order: ['asc', 'desc'][Math.floor(Math.random() * 2)]
    });
    
    const startTime = Date.now();
    const response = http.get(`${BASE_URL}/products/?${params}`, { headers });
    const duration = Date.now() - startTime;
    
    productListTime.add(duration);
    
    const success = check(response, {
        'products list status 200': (r) => r.status === 200,
        'products list has items': (r) => {
            try {
                const body = JSON.parse(r.body);
                return body.items && body.items.length > 0;
            } catch {
                return false;
            }
        },
    });
    
    errorRate.add(!success);
}

// Сценарий: Создание заказа
function createOrder() {
    if (testProducts.length === 0) return;
    
    // Выбираем 1-3 случайных продукта
    const numItems = Math.floor(Math.random() * 3) + 1;
    const selectedProducts = [];
    
    for (let i = 0; i < numItems; i++) {
        const product = testProducts[Math.floor(Math.random() * testProducts.length)];
        selectedProducts.push({
            product_id: product.id,
            quantity: Math.floor(Math.random() * 3) + 1
        });
    }
    
    const orderData = {
        user_email: `loadtest${Math.floor(Math.random() * 10000)}@example.com`,
        items: selectedProducts
    };
    
    const orderHeaders = {
        ...headers,
        'Idempotency-Key': `load-test-${Date.now()}-${Math.random()}`
    };
    
    const startTime = Date.now();
    const response = http.post(
        `${BASE_URL}/orders/`,
        JSON.stringify(orderData),
        { headers: orderHeaders }
    );
    const duration = Date.now() - startTime;
    
    orderCreationTime.add(duration);
    
    const success = check(response, {
        'order creation status': (r) => r.status === 201 || r.status === 409, // 409 для insufficient stock
        'order creation response has id': (r) => {
            if (r.status === 201) {
                try {
                    const body = JSON.parse(r.body);
                    return body.id !== undefined;
                } catch {
                    return false;
                }
            }
            return true; // 409 это ожидаемая ошибка при нехватке стока
        },
    });
    
    if (response.status === 201) {
        successfulOrders.add(1);
    } else {
        failedOrders.add(1);
    }
    
    errorRate.add(!success);
}

// Сценарий: Проверка здоровья
function checkHealth() {
    const response = http.get(`${BASE_URL}/healthz`, { headers });
    
    const success = check(response, {
        'health check status 200': (r) => r.status === 200,
        'health check response format': (r) => {
            try {
                const body = JSON.parse(r.body);
                return body.status === 'healthy';
            } catch {
                return false;
            }
        },
    });
    
    errorRate.add(!success);
}

// Сценарий: Просмотр продуктов и создание заказа
function browseAndOrder() {
    // Сначала просматриваем продукты
    browseProducts();
    
    // Небольшая пауза (имитация пользователя)
    sleep(0.1);
    
    // Затем создаем заказ
    createOrder();
}

// Cleanup - очистка после тестов
export function teardown(data) {
    console.log('🧹 Очистка тестовых данных...');
    
    if (data && data.products) {
        console.log(`📊 Статистика теста:`);
        console.log(`   Продуктов создано: ${data.products.length}`);
        console.log(`   Успешных заказов: ${successfulOrders.count || 0}`);
        console.log(`   Неудачных заказов: ${failedOrders.count || 0}`);
    }
    
    console.log('✅ Нагрузочный тест завершен');
}

// Утилиты для K6
export { browseProducts, createOrder, checkHealth, browseAndOrder };
