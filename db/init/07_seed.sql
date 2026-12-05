BEGIN;

INSERT INTO users (name, surname, address, phone_number)
SELECT
    (ARRAY['Александр', 'Дмитрий', 'Максим', 'Сергей', 'Андрей', 'Алексей', 'Иван', 'Евгений', 'Михаил', 'Анна', 'Елена', 'Ольга', 'Татьяна', 'Екатерина', 'Наталья', 'Мария', 'Светлана', 'Юлия', 'Дарья', 'Виктория'])[1 + (i % 20)],
    (ARRAY['Иванов', 'Смирнов', 'Кузнецов', 'Попов', 'Васильев', 'Петров', 'Соколов', 'Михайлов', 'Новиков', 'Федоров', 'Морозов', 'Волков', 'Алексеев', 'Лебедев', 'Семенов', 'Егоров', 'Павлов', 'Козлов', 'Степанов', 'Николаев'])[1 + (i % 20)],
    'г. Москва, ул. ' || (ARRAY['Тверская', 'Арбат', 'Ленина', 'Мира', 'Садовая', 'Лесная', 'Профсоюзная', 'Гагарина'])[1 + (i % 8)] || ', д. ' || (1 + (i % 100)) || ', кв. ' || (1 + (i % 80)),
    '+7999' || LPAD(i::text, 7, '0')
FROM generate_series(1, 60) AS i;

INSERT INTO couriers (name, phone_number, is_active)
SELECT
    'Курьер ' || (ARRAY['Илья', 'Руслан', 'Денис', 'Артем', 'Роман', 'Кирилл', 'Павел', 'Виктор', 'Олег', 'Григорий'])[i],
    '+7988' || LPAD(i::text, 7, '0'),
    (i <= 8)
FROM generate_series(1, 10) AS i;

INSERT INTO shops (owner_id, name, address, phone_number, accepting_orders) VALUES
(1, 'Цветочный Рай на Арбате', 'г. Москва, ул. Арбат, д. 12', '+74951112233', true),
(2, 'Flora & Decor Тверская', 'г. Москва, ул. Тверская, д. 25', '+74952223344', true),
(3, 'Бутик Пионов Садовая', 'г. Москва, ул. Садовая, д. 8', '+74953334455', true),
(4, 'Мир Роз Профсоюзная', 'г. Москва, ул. Профсоюзная, д. 45', '+74954445566', true),
(5, 'Зеленый Уголок Мира', 'г. Москва, пр-кт Мира, д. 102', '+74955556677', true);

INSERT INTO categories (name) VALUES
('Монобукеты'),
('Авторские сборные букеты'),
('Свадебная флористика'),
('Цветы в коробках и корзинах'),
('Праздничные композиции'),
('Подарки и сладости');

INSERT INTO items (name, type) VALUES

('Роза Ред Наоми (Красная)', 'flower'),
('Роза Аваланж (Белая)', 'flower'),
('Роза Бомбастик (Пионовидная)', 'flower'),
('Пион Сара Бернар (Розовый)', 'flower'),
('Пион Дюшес де Немур (Белый)', 'flower'),
('Тюльпан Стронг Голд (Желтый)', 'flower'),
('Тюльпан Барселона (Малиновый)', 'flower'),
('Гортензия Голубая', 'flower'),
('Гортензия Белоснежная', 'flower'),
('Хризантема кустовая Бакарди', 'flower'),
('Эустома Розовая', 'flower'),
('Гербера Оранжевая', 'flower'),
('Альстромерия Микс', 'flower'),

('Эвкалипт Цинерея', 'greenery'),
('Рускус Итальянский', 'greenery'),
('Гипсофила Белая', 'greenery'),
('Фисташка зелень', 'greenery'),

('Крафтовая бумага матовая', 'packaging'),
('Корейская матовая пленка', 'packaging'),
('Лента атласная 25мм', 'packaging'),
('Шляпная коробка Премиум', 'packaging'),
('Корзина плетеная средняя', 'packaging'),

('Открытка с пожеланием', 'gift'),
('Мягкая игрушка Мишка Тедди', 'gift'),
('Шоколадные конфеты ручной работы', 'sweet');

INSERT INTO flower_details (item_id, type, color, stem_length, life_days) VALUES
(1, 'flower', 'Красный', 60, 10),
(2, 'flower', 'Белый', 60, 10),
(3, 'flower', 'Розовый', 50, 8),
(4, 'flower', 'Розовый', 45, 7),
(5, 'flower', 'Белый', 45, 7),
(6, 'flower', 'Желтый', 40, 6),
(7, 'flower', 'Малиновый', 40, 6),
(8, 'flower', 'Голубой', 50, 9),
(9, 'flower', 'Белый', 50, 9),
(10, 'flower', 'Белый', 60, 14),
(11, 'flower', 'Розовый', 55, 12),
(12, 'flower', 'Оранжевый', 50, 10),
(13, 'flower', 'Разноцветный', 60, 14);

INSERT INTO item_prices (shop_id, item_id, valid_from, price, valid_to)
SELECT
    s.shop_id,
    i.item_id,
    now() - INTERVAL '60 days',
    ROUND((80 + (i.item_id * 15) + (s.shop_id * 5))::numeric, 2),
    now() - INTERVAL '10 days'
FROM shops s
CROSS JOIN items i;

INSERT INTO item_prices (shop_id, item_id, valid_from, price, valid_to)
SELECT
    s.shop_id,
    i.item_id,
    now() - INTERVAL '10 days',
    ROUND((95 + (i.item_id * 18) + (s.shop_id * 7))::numeric, 2),
    NULL
FROM shops s
CROSS JOIN items i;

INSERT INTO products (shop_id, category_id, name, price, is_active) VALUES

(1, 1, 'Классика страсти: 25 красных роз', 4500.00, true),
(1, 1, 'Белоснежная нежность: 15 роз Аваланж', 3200.00, true),
(1, 2, 'Летнее вдохновение с эвкалиптом', 3800.00, true),
(1, 4, 'Шляпная коробка с пионами и розами', 6500.00, true),

(2, 1, 'Солнечный день: 21 желтый тюльпан', 2800.00, true),
(2, 2, 'Голубая лагуна с гортензией', 4900.00, true),
(2, 5, 'Праздничный микс с эустомой и герберой', 3600.00, true),

(3, 1, 'Королевские пионы Сара Бернар 11 шт', 5900.00, true),
(3, 2, 'Воздушный комплимент с гипсофилой', 2500.00, true),
(3, 3, 'Свадебный букет Невесты', 7200.00, true),

(4, 1, 'Пионовидный восторг: 19 роз Бомбастик', 5400.00, true),
(4, 4, 'Бархатный закат в коробке', 4200.00, true),

(5, 2, 'Полевой ветерок с хризантемами', 2700.00, true),
(5, 5, 'Грандиозный юбилейный букет', 8900.00, true),
(5, 6, 'Сладкий сюрприз с мишкой и розами', 4100.00, true);

INSERT INTO product_components (product_id, item_id, quantity) VALUES

(1, 1, 25), (1, 20, 1),

(2, 2, 15), (2, 18, 1), (2, 20, 1),

(3, 1, 7), (3, 11, 5), (3, 14, 3), (3, 19, 1), (3, 20, 1),

(4, 4, 7), (4, 3, 7), (4, 21, 1), (4, 20, 1),

(5, 6, 21), (5, 18, 1), (5, 20, 1),

(6, 8, 3), (6, 2, 5), (6, 14, 4), (6, 19, 1), (6, 20, 1),

(7, 12, 5), (7, 11, 7), (7, 15, 3), (7, 18, 1),

(8, 4, 11), (8, 20, 1),

(9, 13, 5), (9, 16, 5), (9, 18, 1),

(10, 2, 9), (10, 5, 5), (10, 14, 5), (10, 20, 2),

(11, 3, 19), (11, 19, 1), (11, 20, 1),

(12, 1, 5), (12, 7, 5), (12, 21, 1),

(13, 10, 7), (13, 17, 3), (13, 18, 1),

(14, 1, 15), (14, 8, 5), (14, 4, 7), (14, 22, 1),

(15, 1, 7), (15, 24, 1), (15, 25, 1), (15, 23, 1);

INSERT INTO stock_batches (shop_id, item_id, qty_initial, qty_on_hand, received_at, expires_at)
SELECT
    s.shop_id,
    i.item_id,
    150 + (s.shop_id * 20) + (i.item_id * 5) AS qty_initial,
    150 + (s.shop_id * 20) + (i.item_id * 5) AS qty_on_hand,
    now() - (b * INTERVAL '2 days'),
    CASE WHEN fd.life_days IS NOT NULL THEN (now() - (b * INTERVAL '2 days')) + (fd.life_days * INTERVAL '1 day') ELSE NULL END AS expires_at
FROM shops s
CROSS JOIN items i
LEFT JOIN flower_details fd ON fd.item_id = i.item_id
CROSS JOIN generate_series(1, 2) AS b;

INSERT INTO orders (
    user_id, shop_id, courier_id, status, is_delivery,
    recipient_name, recipient_phone, delivery_address,
    delivery_at, created_at
)
SELECT
    6 + (i % 45),
    1 + (i % 5),
    CASE WHEN (i % 5) = 0 THEN NULL ELSE 1 + (i % 8) END,
    CASE WHEN i <= 150 THEN 'delivered' WHEN i <= 158 AND i % 5 <> 0 THEN 'delivering' WHEN i <= 185 THEN 'assembling' WHEN i <= 195 THEN 'new' ELSE 'cancelled' END,
    ((i % 5) != 0),
    'Получатель ' || i,
    '+7999' || LPAD((i + 1000)::text, 7, '0'),
    CASE WHEN (i % 5) != 0 THEN 'г. Москва, ул. Цветочная, д. ' || (1 + (i % 50)) ELSE NULL END,
    now() - (30 - (i * 0.15)) * INTERVAL '1 day',
    now() - (30 - (i * 0.15)) * INTERVAL '1 day' - INTERVAL '2 hours'
FROM generate_series(1, 200) AS i;

INSERT INTO order_items (order_id, product_id, quantity, unit_price)
SELECT o.order_id, CASE WHEN o.order_id % 7 = 0 THEN NULL ELSE p.product_id END,
    1 + o.order_id % 2, CASE WHEN o.order_id % 7 = 0 THEN 3500 ELSE p.price END
FROM orders o
CROSS JOIN LATERAL (
    SELECT product_id, price FROM products WHERE shop_id = o.shop_id
    ORDER BY product_id OFFSET (o.order_id % 2) LIMIT 1
) p;

INSERT INTO order_items (order_id, product_id, quantity, unit_price)
SELECT o.order_id, p.product_id, 1, p.price
FROM orders o
CROSS JOIN LATERAL (
    SELECT product_id, price FROM products WHERE shop_id = o.shop_id ORDER BY product_id DESC LIMIT 1
) p
WHERE o.order_id % 3 = 0;

INSERT INTO order_item_components (order_item_id, item_id, quantity)
SELECT
    oi.order_item_id,
    pc.item_id,
    pc.quantity
FROM order_items oi
INNER JOIN product_components pc ON pc.product_id = oi.product_id
WHERE oi.product_id IS NOT NULL;

INSERT INTO order_item_components (order_item_id, item_id, quantity)
SELECT
    oi.order_item_id,
    1,
    15
FROM order_items oi
WHERE oi.product_id IS NULL;

INSERT INTO order_item_components (order_item_id, item_id, quantity)
SELECT
    oi.order_item_id,
    14,
    3
FROM order_items oi
WHERE oi.product_id IS NULL;

INSERT INTO order_item_components (order_item_id, item_id, quantity)
SELECT
    oi.order_item_id,
    18,
    1
FROM order_items oi
WHERE oi.product_id IS NULL;

INSERT INTO stock_operations (shop_id, order_id, operation_type, created_at, comment)
SELECT
    shop_id,
    NULL,
    'receipt',
    received_at,
    'Плановое поступление партии #' || batch_id
FROM stock_batches;

INSERT INTO stock_movements (operation_id, batch_id, qty_delta)
SELECT
    so.operation_id,
    sb.batch_id,
    sb.qty_initial
FROM stock_batches sb
INNER JOIN stock_operations so ON so.shop_id = sb.shop_id AND so.comment = 'Плановое поступление партии #' || sb.batch_id;

DO $$
DECLARE
    v_order_ids BIGINT[];
BEGIN
    SELECT array_agg(order_id) INTO v_order_ids FROM orders;
    CALL import_order_stock_history(v_order_ids);
END;
$$;

INSERT INTO reviews (order_id, rating, comment, created_at)
SELECT
    o.order_id,
    CASE WHEN o.order_id % 10 = 0 THEN 3 WHEN o.order_id % 25 = 0 THEN 1 WHEN o.order_id % 4 = 0 THEN 4 ELSE 5 END,
    (ARRAY[
        'Прекрасный свежий букет, доставка точно ко времени!',
        'Цветы простояли больше недели, аромат потрясающий.',
        'Именинница в восторге, букет точь-в-точь как на фото.',
        'Быстрая доставка, очень вежливый курьер.',
        'Букет красивый, но открытку подписали с ошибкой.',
        'Упаковка помялась при доставке, но цветы целые.',
        'Лучший цветочный маркетплейс, заказываю только здесь!'
    ])[1 + (o.order_id % 7)],
    o.delivery_at + INTERVAL '2 hours'
FROM orders o
WHERE o.status = 'delivered' AND o.order_id <= 140;

REFRESH MATERIALIZED VIEW mv_shop_ratings;

COMMIT
