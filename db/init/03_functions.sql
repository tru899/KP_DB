CREATE OR REPLACE PROCEDURE process_order_stock_fifo(p_order_id BIGINT)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
DECLARE
    v_shop_id BIGINT;
    v_order_status VARCHAR(20);
    v_operation_id BIGINT;
    v_remaining_needed BIGINT;
    v_stock_checked_at TIMESTAMPTZ;
    v_deduct INTEGER;
    rec RECORD;
    v_batch RECORD;
BEGIN

    SELECT shop_id, status
    INTO v_shop_id, v_order_status
    FROM orders
    WHERE order_id = p_order_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Заказ % не найден', p_order_id;
    END IF;

    IF v_order_status <> 'new' THEN
        RAISE EXCEPTION
            'Нельзя списать остатки для заказа %: текущий статус "%", требуется "new"',
            p_order_id, v_order_status;
    END IF;

    PERFORM 1 FROM shops WHERE shop_id = v_shop_id FOR NO KEY UPDATE;

    IF NOT EXISTS (
        SELECT 1
        FROM order_items
        WHERE order_id = p_order_id
    ) THEN
        RAISE EXCEPTION 'Заказ % не содержит позиций', p_order_id;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM order_items oi
        WHERE oi.order_id = p_order_id
          AND NOT EXISTS (
              SELECT 1
              FROM order_item_components oic
              WHERE oic.order_item_id = oi.order_item_id
          )
    ) THEN
        RAISE EXCEPTION
            'В заказе % есть позиции без состава компонентов',
            p_order_id;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM order_items oi
        INNER JOIN products p ON p.product_id = oi.product_id
        WHERE oi.order_id = p_order_id
          AND p.shop_id <> v_shop_id
    ) THEN
        RAISE EXCEPTION
            'Заказ % содержит товар другого магазина',
            p_order_id;
    END IF;

    INSERT INTO stock_operations (
        shop_id,
        order_id,
        operation_type,
        comment
    )
    VALUES (
        v_shop_id,
        p_order_id,
        'sale',
        'Автоматическое списание по заказу #' || p_order_id
    )
    RETURNING operation_id INTO v_operation_id;

    FOR rec IN
        SELECT
            oic.item_id,
            SUM(oic.quantity::BIGINT * oi.quantity::BIGINT)
                AS total_needed,
            it.name AS item_name
        FROM order_items oi
        INNER JOIN order_item_components oic
            ON oic.order_item_id = oi.order_item_id
        INNER JOIN items it
            ON it.item_id = oic.item_id
        WHERE oi.order_id = p_order_id
        GROUP BY oic.item_id, it.name
        ORDER BY oic.item_id
    LOOP
        v_remaining_needed := rec.total_needed;
        v_stock_checked_at := clock_timestamp();

        FOR v_batch IN
            SELECT
                batch_id,
                qty_on_hand
            FROM stock_batches
            WHERE shop_id = v_shop_id
              AND item_id = rec.item_id
              AND qty_on_hand > 0
              AND (
                  expires_at IS NULL
                  OR expires_at > v_stock_checked_at
              )
            ORDER BY
                expires_at ASC NULLS LAST,
                received_at ASC,
                batch_id ASC
            FOR UPDATE
        LOOP
            EXIT WHEN v_remaining_needed <= 0;

            v_deduct := LEAST(
                v_batch.qty_on_hand::BIGINT,
                v_remaining_needed
            )::INTEGER;

            UPDATE stock_batches
            SET qty_on_hand = qty_on_hand - v_deduct
            WHERE batch_id = v_batch.batch_id
              AND qty_on_hand >= v_deduct
              AND (expires_at IS NULL OR expires_at > clock_timestamp());

            CONTINUE WHEN NOT FOUND;

            INSERT INTO stock_movements (
                operation_id,
                batch_id,
                qty_delta
            )
            VALUES (
                v_operation_id,
                v_batch.batch_id,
                -v_deduct
            );

            v_remaining_needed := v_remaining_needed - v_deduct;
        END LOOP;

        IF v_remaining_needed > 0 THEN
            RAISE EXCEPTION
                'Недостаточно остатков для позиции "%" (id: %) в магазине %. Не хватает % шт.',
                rec.item_name,
                rec.item_id,
                v_shop_id,
                v_remaining_needed;
        END IF;
    END LOOP;

    UPDATE orders
    SET status = 'assembling'
    WHERE order_id = p_order_id
      AND status = 'new';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Не удалось перевести заказ % в статус assembling',
            p_order_id;
    END IF;
END;
$$;

CREATE OR REPLACE PROCEDURE receive_supply(
    p_shop_id BIGINT,
    p_item_id BIGINT,
    p_qty INTEGER,
    p_comment TEXT DEFAULT NULL
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
DECLARE
    v_operation_id BIGINT;
    v_batch_id BIGINT;
    v_life_days SMALLINT;
    v_expires_at TIMESTAMPTZ;
BEGIN
    IF p_qty IS NULL OR p_qty <= 0 THEN
        RAISE EXCEPTION
            'Количество в поставке должно быть положительным, получено %',
            p_qty;
    END IF;

    IF p_shop_id IS NULL OR p_item_id IS NULL THEN
        RAISE EXCEPTION
            'Необходимо указать магазин и складскую позицию';
    END IF;

    PERFORM 1 FROM shops WHERE shop_id = p_shop_id FOR NO KEY UPDATE;

    SELECT life_days
    INTO v_life_days
    FROM flower_details
    WHERE item_id = p_item_id;

    v_expires_at := CASE WHEN v_life_days IS NOT NULL THEN now() + make_interval(days => v_life_days) ELSE NULL END;

    INSERT INTO stock_operations (
        shop_id,
        order_id,
        operation_type,
        comment
    )
    VALUES (
        p_shop_id,
        NULL,
        'receipt',
        COALESCE(
            p_comment,
            'Поставка товара id ' || p_item_id
        )
    )
    RETURNING operation_id INTO v_operation_id;

    INSERT INTO stock_batches (
        shop_id,
        item_id,
        qty_initial,
        qty_on_hand,
        received_at,
        expires_at
    )
    VALUES (
        p_shop_id,
        p_item_id,
        p_qty,
        p_qty,
        now(),
        v_expires_at
    )
    RETURNING batch_id INTO v_batch_id;

    INSERT INTO stock_movements (
        operation_id,
        batch_id,
        qty_delta
    )
    VALUES (
        v_operation_id,
        v_batch_id,
        p_qty
    );
END;
$$;

CREATE OR REPLACE PROCEDURE cancel_order(p_order_id BIGINT)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
DECLARE
    v_order orders%ROWTYPE;
    v_sale_id BIGINT;
    v_return_id BIGINT;
    rec RECORD;
BEGIN
    SELECT * INTO v_order FROM orders WHERE order_id = p_order_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Заказ % не найден', p_order_id USING ERRCODE = 'P0002';
    END IF;
    IF v_order.status NOT IN ('new', 'assembling') THEN
        RAISE EXCEPTION 'Заказ % в статусе % нельзя отменить', p_order_id, v_order.status;
    END IF;

    PERFORM 1 FROM shops WHERE shop_id = v_order.shop_id FOR NO KEY UPDATE;

    SELECT operation_id INTO v_sale_id FROM stock_operations
    WHERE order_id = p_order_id AND operation_type = 'sale';

    IF v_sale_id IS NOT NULL THEN
        INSERT INTO stock_operations (shop_id, order_id, operation_type)
        VALUES (v_order.shop_id, p_order_id, 'return')
        RETURNING operation_id INTO v_return_id;

        FOR rec IN
            SELECT m.batch_id, -m.qty_delta AS quantity
            FROM stock_movements m
            INNER JOIN stock_batches b ON b.batch_id = m.batch_id
            WHERE m.operation_id = v_sale_id
            ORDER BY b.item_id, b.expires_at NULLS LAST, b.received_at, b.batch_id
        LOOP
            UPDATE stock_batches SET qty_on_hand = qty_on_hand + rec.quantity
            WHERE batch_id = rec.batch_id;
            INSERT INTO stock_movements (operation_id, batch_id, qty_delta)
            VALUES (v_return_id, rec.batch_id, rec.quantity);
        END LOOP;
    ELSIF v_order.status = 'assembling' THEN
        RAISE EXCEPTION 'У принятого заказа % отсутствует складское списание', p_order_id;
    END IF;

    UPDATE orders SET status = 'cancelled', courier_id = NULL WHERE order_id = p_order_id;
END;
$$;

CREATE OR REPLACE PROCEDURE write_off_batch(p_shop_id BIGINT, p_batch_id BIGINT, p_qty INTEGER, p_reason TEXT)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
DECLARE
    v_operation_id BIGINT;
BEGIN
    IF p_qty IS NULL OR p_qty <= 0 OR NULLIF(btrim(p_reason), '') IS NULL THEN
        RAISE EXCEPTION 'Укажите положительное количество и причину списания';
    END IF;
    PERFORM 1 FROM shops WHERE shop_id = p_shop_id FOR NO KEY UPDATE;
    UPDATE stock_batches SET qty_on_hand = qty_on_hand - p_qty
    WHERE shop_id = p_shop_id AND batch_id = p_batch_id AND qty_on_hand >= p_qty;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Партия отсутствует на складе магазина или остатка недостаточно';
    END IF;
    INSERT INTO stock_operations (shop_id, operation_type, comment)
    VALUES (p_shop_id, 'write_off', p_reason) RETURNING operation_id INTO v_operation_id;
    INSERT INTO stock_movements (operation_id, batch_id, qty_delta)
    VALUES (v_operation_id, p_batch_id, -p_qty);
END;
$$;

CREATE OR REPLACE PROCEDURE set_item_price(p_shop_id BIGINT, p_item_id BIGINT, p_price NUMERIC)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
DECLARE
    v_from TIMESTAMPTZ;
    v_until TIMESTAMPTZ;
BEGIN
    PERFORM 1 FROM shops WHERE shop_id = p_shop_id FOR NO KEY UPDATE;
    v_from := clock_timestamp();
    SELECT min(valid_from) INTO v_until FROM item_prices
    WHERE shop_id = p_shop_id AND item_id = p_item_id AND valid_from > v_from;
    UPDATE item_prices SET valid_to = v_from
    WHERE shop_id = p_shop_id AND item_id = p_item_id AND valid_from < v_from
        AND (valid_to IS NULL OR valid_to > v_from);
    INSERT INTO item_prices (shop_id, item_id, valid_from, valid_to, price)
    VALUES (p_shop_id, p_item_id, v_from, v_until, p_price);
END;
$$;

CREATE OR REPLACE PROCEDURE import_order_stock_history(p_order_ids BIGINT[])
LANGUAGE plpgsql
AS $$
BEGIN
    CREATE TEMP TABLE history_sales ON COMMIT DROP AS
    SELECT o.order_id, o.shop_id, oc.item_id, date_trunc('day', o.created_at) AS received_at,
        SUM(oi.quantity * oc.quantity)::INTEGER AS quantity
    FROM orders o
    INNER JOIN order_items oi USING (order_id)
    INNER JOIN order_item_components oc USING (order_item_id)
    WHERE o.order_id = ANY(p_order_ids) AND o.status IN ('assembling', 'delivering', 'delivered')
    GROUP BY o.order_id, o.shop_id, oc.item_id, date_trunc('day', o.created_at);

    CREATE TEMP TABLE history_batches ON COMMIT DROP AS
    WITH inserted AS (
        INSERT INTO stock_batches (shop_id, item_id, qty_initial, qty_on_hand, received_at, expires_at)
        SELECT s.shop_id, s.item_id, SUM(s.quantity), 0, s.received_at,
            s.received_at + make_interval(days => f.life_days)
        FROM history_sales s
        LEFT JOIN flower_details f USING (item_id)
        GROUP BY s.shop_id, s.item_id, s.received_at, f.life_days
        RETURNING batch_id, shop_id, item_id, qty_initial, received_at
    )
    SELECT * FROM inserted;

    WITH receipts AS (
        INSERT INTO stock_operations (shop_id, order_id, operation_type, created_at, comment)
        SELECT
            shop_id,
            NULL,
            'receipt',
            received_at,
            'Плановое поступление партии #' || batch_id
        FROM history_batches
        RETURNING operation_id, shop_id, comment
    )
    INSERT INTO stock_movements (operation_id, batch_id, qty_delta)
    SELECT
        so.operation_id,
        sb.batch_id,
        sb.qty_initial
    FROM history_batches sb
    INNER JOIN receipts so ON so.shop_id = sb.shop_id AND so.comment = 'Плановое поступление партии #' || sb.batch_id;

    WITH sales AS (
        INSERT INTO stock_operations (shop_id, order_id, operation_type, created_at)
        SELECT shop_id, order_id, 'sale', created_at FROM orders
        WHERE order_id = ANY(p_order_ids) AND status IN ('assembling', 'delivering', 'delivered')
        RETURNING order_id, operation_id
    )
    INSERT INTO stock_movements (operation_id, batch_id, qty_delta)
    SELECT op.operation_id, b.batch_id, -s.quantity FROM history_sales s
    INNER JOIN sales op ON op.order_id = s.order_id
    INNER JOIN history_batches b ON b.shop_id = s.shop_id AND b.item_id = s.item_id
        AND b.received_at = s.received_at;

    DROP TABLE pg_temp.history_sales, pg_temp.history_batches;
END;
$$
