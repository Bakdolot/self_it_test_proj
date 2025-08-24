-- SQL скрипт для генерации тестовых данных
-- Заполняет таблицы products, orders, order_items тестовыми данными

-- Очистка существующих данных (опционально)
-- TRUNCATE TABLE order_items CASCADE;
-- TRUNCATE TABLE orders CASCADE;
-- TRUNCATE TABLE products CASCADE;

-- Генерация 100 продуктов
INSERT INTO products (id, name, price, stock, is_active, created_at, updated_at)
SELECT 
    gen_random_uuid() as id,
    'Product ' || LPAD(i::text, 3, '0') as name,
    (RANDOM() * 1000 + 10)::NUMERIC(12,2) as price,
    (RANDOM() * 100 + 1)::INTEGER as stock,
    CASE WHEN RANDOM() > 0.1 THEN true ELSE false END as is_active,
    NOW() - (RANDOM() * INTERVAL '30 days') as created_at,
    NOW() as updated_at
FROM generate_series(1, 100) as i;

-- Генерация 100 заказов с разными статусами
INSERT INTO orders (id, user_email, status, items_total, payment_id, created_at, updated_at)
SELECT 
    gen_random_uuid() as id,
    'user' || LPAD(i::text, 3, '0') || '@example.com' as user_email,
    (ARRAY['created', 'reserved', 'paid', 'shipped', 'delivered', 'canceled'])[(RANDOM() * 6 + 1)::INTEGER] as status,
    (RANDOM() * 500 + 50)::NUMERIC(12,2) as items_total,
    CASE WHEN RANDOM() > 0.3 THEN 'pay_' || substr(md5(random()::text), 1, 16) ELSE NULL END as payment_id,
    NOW() - (RANDOM() * INTERVAL '30 days') as created_at,
    NOW() as updated_at
FROM generate_series(1, 100) as i;

-- Генерация order_items для каждого заказа (1-3 товара на заказ)
INSERT INTO order_items (id, order_id, product_id, quantity, price, created_at, updated_at)
SELECT 
    gen_random_uuid() as id,
    o.id as order_id,
    p.id as product_id,
    (RANDOM() * 5 + 1)::INTEGER as quantity,
    p.price as price,
    o.created_at as created_at,
    o.updated_at as updated_at
FROM orders o
CROSS JOIN LATERAL (
    SELECT p.id, p.price
    FROM products p
    WHERE p.is_active = true
    ORDER BY RANDOM()
    LIMIT (RANDOM() * 3 + 1)::INTEGER
) p
WHERE o.id IN (
    SELECT id FROM orders 
    ORDER BY RANDOM() 
    LIMIT 100
);

-- Генерация idempotency keys для некоторых заказов
INSERT INTO idempotency_keys (id, key, request_hash, order_id, created_at, updated_at)
SELECT 
    gen_random_uuid() as id,
    'key_' || substr(md5(random()::text), 1, 16) as key,
    substr(md5(random()::text), 1, 64) as request_hash,
    o.id as order_id,
    o.created_at as created_at,
    o.updated_at as updated_at
FROM orders o
WHERE RANDOM() > 0.5
LIMIT 50;

-- Генерация outbox событий
INSERT INTO outbox (id, event_type, payload_json, status, attempts, next_attempt_at, created_at, updated_at)
SELECT 
    gen_random_uuid() as id,
    (ARRAY['order.created', 'order.paid', 'order.shipped', 'order.delivered', 'order.canceled'])[(RANDOM() * 5 + 1)::INTEGER] as event_type,
    json_build_object(
        'order_id', o.id,
        'user_email', o.user_email,
        'total', o.items_total,
        'status', o.status,
        'timestamp', o.created_at
    )::text as payload_json,
    (ARRAY['pending', 'processing', 'completed', 'failed'])[(RANDOM() * 4 + 1)::INTEGER] as status,
    (RANDOM() * 3)::INTEGER as attempts,
    CASE WHEN RANDOM() > 0.7 THEN NOW() + (RANDOM() * INTERVAL '1 hour') ELSE NULL END as next_attempt_at,
    o.created_at as created_at,
    o.updated_at as updated_at
FROM orders o
WHERE RANDOM() > 0.3
LIMIT 70;

-- Обновление items_total в orders на основе реальных order_items
UPDATE orders 
SET items_total = (
    SELECT COALESCE(SUM(oi.quantity * oi.price), 0)
    FROM order_items oi
    WHERE oi.order_id = orders.id
)
WHERE id IN (SELECT DISTINCT order_id FROM order_items);

-- Вывод статистики
SELECT 
    'Products' as table_name,
    COUNT(*) as count
FROM products
UNION ALL
SELECT 
    'Orders' as table_name,
    COUNT(*) as count
FROM orders
UNION ALL
SELECT 
    'Order Items' as table_name,
    COUNT(*) as count
FROM order_items
UNION ALL
SELECT 
    'Idempotency Keys' as table_name,
    COUNT(*) as count
FROM idempotency_keys
UNION ALL
SELECT 
    'Outbox Events' as table_name,
    COUNT(*) as count
FROM outbox
ORDER BY table_name;
