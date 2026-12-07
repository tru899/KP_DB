CREATE OR REPLACE FUNCTION fn_audit_log_changes()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_record_key JSONB;
    v_old_data JSONB;
    v_new_data JSONB;
    v_changed_by VARCHAR(50);
BEGIN
    v_changed_by := SESSION_USER;

    IF TG_OP = 'INSERT' THEN
        v_new_data := to_jsonb(NEW);

        IF TG_TABLE_NAME = 'orders' THEN
            v_record_key := jsonb_build_object(
                'order_id', NEW.order_id
            );
        ELSIF TG_TABLE_NAME = 'item_prices' THEN
            v_record_key := jsonb_build_object(
                'shop_id', NEW.shop_id,
                'item_id', NEW.item_id,
                'valid_from', NEW.valid_from
            );
        END IF;

    ELSIF TG_OP = 'UPDATE' THEN
        v_old_data := to_jsonb(OLD);
        v_new_data := to_jsonb(NEW);

        IF TG_TABLE_NAME = 'orders' THEN
            v_record_key := jsonb_build_object(
                'order_id', NEW.order_id
            );
        ELSIF TG_TABLE_NAME = 'item_prices' THEN
            v_record_key := jsonb_build_object(
                'shop_id', NEW.shop_id,
                'item_id', NEW.item_id,
                'valid_from', NEW.valid_from
            );
        END IF;

    ELSIF TG_OP = 'DELETE' THEN
        v_old_data := to_jsonb(OLD);

        IF TG_TABLE_NAME = 'orders' THEN
            v_record_key := jsonb_build_object(
                'order_id', OLD.order_id
            );
        ELSIF TG_TABLE_NAME = 'item_prices' THEN
            v_record_key := jsonb_build_object(
                'shop_id', OLD.shop_id,
                'item_id', OLD.item_id,
                'valid_from', OLD.valid_from
            );
        END IF;
    END IF;

    INSERT INTO audit_log (
        table_name,
        record_key,
        operation,
        old_data,
        new_data,
        changed_by
    )
    VALUES (
        TG_TABLE_NAME,
        v_record_key,
        TG_OP,
        v_old_data,
        v_new_data,
        v_changed_by
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_audit_orders
AFTER INSERT OR UPDATE OR DELETE ON orders
FOR EACH ROW
EXECUTE FUNCTION fn_audit_log_changes();

CREATE TRIGGER trg_audit_item_prices
AFTER INSERT OR UPDATE OR DELETE ON item_prices
FOR EACH ROW
EXECUTE FUNCTION fn_audit_log_changes();

CREATE OR REPLACE FUNCTION fn_check_shop_accepting_orders()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_accepting BOOLEAN;
    v_shop_name VARCHAR(100);
BEGIN
    SELECT accepting_orders, name
    INTO v_accepting, v_shop_name
    FROM shops
    WHERE shop_id = NEW.shop_id
    FOR NO KEY UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Магазин с id % не найден',
            NEW.shop_id;
    END IF;

    IF NOT v_accepting THEN
        RAISE EXCEPTION
            'Магазин "%" (id: %) временно приостановил прием заказов',
            v_shop_name,
            NEW.shop_id;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_check_shop_accepting_orders
BEFORE INSERT ON orders
FOR EACH ROW
EXECUTE FUNCTION fn_check_shop_accepting_orders();

CREATE OR REPLACE FUNCTION fn_prevent_order_shop_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM order_items
        WHERE order_id = NEW.order_id
    ) THEN
        RAISE EXCEPTION
            'Нельзя изменить магазин заказа #% после добавления позиций',
            NEW.order_id;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_prevent_order_shop_change
BEFORE UPDATE ON orders
FOR EACH ROW
WHEN (OLD.shop_id IS DISTINCT FROM NEW.shop_id)
EXECUTE FUNCTION fn_prevent_order_shop_change();

CREATE OR REPLACE FUNCTION fn_check_order_item_shop()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_shop_id BIGINT;
    v_product_shop_id BIGINT;
BEGIN
    IF NEW.product_id IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT shop_id
    INTO v_order_shop_id
    FROM orders
    WHERE order_id = NEW.order_id
    FOR SHARE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Заказ с id % не найден',
            NEW.order_id;
    END IF;

    SELECT shop_id
    INTO v_product_shop_id
    FROM products
    WHERE product_id = NEW.product_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Товар с id % не найден',
            NEW.product_id;
    END IF;

    IF v_order_shop_id <> v_product_shop_id THEN
        RAISE EXCEPTION
            'Товар % принадлежит магазину %, а заказ % принадлежит магазину %',
            NEW.product_id,
            v_product_shop_id,
            NEW.order_id,
            v_order_shop_id;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_check_order_item_shop
BEFORE INSERT OR UPDATE OF order_id, product_id ON order_items
FOR EACH ROW
EXECUTE FUNCTION fn_check_order_item_shop();

CREATE OR REPLACE FUNCTION fn_check_stock_operation_shop()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_shop_id BIGINT;
BEGIN
    IF NEW.order_id IS NOT NULL THEN
        SELECT shop_id
        INTO v_order_shop_id
        FROM orders
        WHERE order_id = NEW.order_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Заказ с id % не найден',
                NEW.order_id;
        END IF;

        IF v_order_shop_id <> NEW.shop_id THEN
            RAISE EXCEPTION
                'Операция относится к магазину %, но заказ % принадлежит магазину %',
                NEW.shop_id,
                NEW.order_id,
                v_order_shop_id;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_check_stock_operation_shop
BEFORE INSERT OR UPDATE OF shop_id, order_id ON stock_operations
FOR EACH ROW
EXECUTE FUNCTION fn_check_stock_operation_shop();

CREATE OR REPLACE FUNCTION fn_check_stock_movement_shop()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_operation_shop_id BIGINT;
    v_operation_type VARCHAR(20);
    v_batch_shop_id BIGINT;
BEGIN
    SELECT shop_id, operation_type
    INTO v_operation_shop_id, v_operation_type
    FROM stock_operations
    WHERE operation_id = NEW.operation_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Складская операция % не найдена',
            NEW.operation_id;
    END IF;

    SELECT shop_id
    INTO v_batch_shop_id
    FROM stock_batches
    WHERE batch_id = NEW.batch_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Складская партия % не найдена',
            NEW.batch_id;
    END IF;

    IF v_operation_shop_id <> v_batch_shop_id THEN
        RAISE EXCEPTION
            'Операция магазина % не может изменять партию магазина %',
            v_operation_shop_id,
            v_batch_shop_id;
    END IF;

    IF v_operation_type IN ('receipt', 'return')
       AND NEW.qty_delta < 0 THEN
        RAISE EXCEPTION
            'Для операции "%" движение должно быть положительным',
            v_operation_type;
    END IF;

    IF v_operation_type IN ('sale', 'write_off')
       AND NEW.qty_delta > 0 THEN
        RAISE EXCEPTION
            'Для операции "%" движение должно быть отрицательным',
            v_operation_type;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_check_stock_movement_shop
BEFORE INSERT ON stock_movements
FOR EACH ROW
EXECUTE FUNCTION fn_check_stock_movement_shop();

CREATE OR REPLACE FUNCTION fn_prevent_stock_movement_modification()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Складские движения нельзя изменять или удалять. Для исправления создайте компенсирующую операцию.';

    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_stock_movements_append_only
BEFORE UPDATE OR DELETE ON stock_movements
FOR EACH ROW
EXECUTE FUNCTION fn_prevent_stock_movement_modification();

CREATE OR REPLACE FUNCTION fn_check_review_eligibility()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_status VARCHAR(20);
BEGIN
    SELECT status
    INTO v_order_status
    FROM orders
    WHERE order_id = NEW.order_id
    FOR SHARE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Заказ с id % не найден',
            NEW.order_id;
    END IF;

    IF v_order_status <> 'delivered' THEN
        RAISE EXCEPTION
            'Нельзя оставить отзыв на заказ #% со статусом "%" (требуется delivered)',
            NEW.order_id,
            v_order_status;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_check_review_eligibility
BEFORE INSERT OR UPDATE OF order_id, rating ON reviews
FOR EACH ROW
EXECUTE FUNCTION fn_check_review_eligibility();

CREATE OR REPLACE FUNCTION fn_check_order_item_has_components()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_item_id BIGINT;
    v_comp_count BIGINT;
BEGIN
    IF TG_TABLE_NAME = 'order_items' THEN
        v_order_item_id := NEW.order_item_id;
    ELSE
        v_order_item_id := OLD.order_item_id;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM order_items
        WHERE order_item_id = v_order_item_id
    ) THEN
        RETURN NULL;
    END IF;

    SELECT COUNT(*)
    INTO v_comp_count
    FROM order_item_components
    WHERE order_item_id = v_order_item_id;

    IF v_comp_count = 0 THEN
        RAISE EXCEPTION
            'Позиция заказа #% обязана содержать минимум один компонент',
            v_order_item_id;
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    RETURN NEW;
END;
$$;

CREATE CONSTRAINT TRIGGER trg_check_order_item_components
AFTER INSERT OR UPDATE ON order_items
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION fn_check_order_item_has_components();

CREATE CONSTRAINT TRIGGER trg_check_order_item_components_change
AFTER UPDATE OF order_item_id OR DELETE ON order_item_components
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION fn_check_order_item_has_components();

CREATE OR REPLACE FUNCTION fn_auto_pause_shop()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM stock_batches b
        INNER JOIN item_prices ip ON ip.shop_id = b.shop_id AND ip.item_id = b.item_id
        WHERE b.shop_id = NEW.shop_id AND b.qty_on_hand > 0 AND (b.expires_at IS NULL OR b.expires_at > now())
            AND ip.valid_from <= now() AND (ip.valid_to IS NULL OR ip.valid_to > now())
    ) AND NOT EXISTS (
        SELECT 1 FROM v_product_availability WHERE shop_id = NEW.shop_id AND in_stock
    ) THEN
        UPDATE shops SET accepting_orders = false WHERE shop_id = NEW.shop_id AND accepting_orders;
    END IF;
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_auto_pause_shop
AFTER UPDATE OF qty_on_hand ON stock_batches
FOR EACH ROW WHEN (OLD.qty_on_hand > NEW.qty_on_hand)
EXECUTE FUNCTION fn_auto_pause_shop();

CREATE OR REPLACE FUNCTION fn_check_order_transition()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status = 'assembling' AND OLD.status = 'new' AND EXISTS (
        SELECT 1 FROM stock_operations WHERE order_id = NEW.order_id AND operation_type = 'sale'
    ) THEN
        RETURN NEW;
    END IF;
    IF NEW.status = 'cancelled' AND (OLD.status = 'new' OR (OLD.status = 'assembling' AND EXISTS (
        SELECT 1 FROM stock_operations WHERE order_id = NEW.order_id AND operation_type = 'return'
    ))) THEN
        RETURN NEW;
    END IF;
    IF OLD.status = 'assembling' AND ((NEW.is_delivery AND NEW.status = 'delivering')
        OR (NOT NEW.is_delivery AND NEW.status = 'delivered')) THEN
        RETURN NEW;
    END IF;
    IF OLD.status = 'delivering' AND NEW.status = 'delivered' THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'Недопустимый переход заказа % из % в %', NEW.order_id, OLD.status, NEW.status;
END;
$$;

CREATE TRIGGER trg_check_order_transition
BEFORE UPDATE OF status ON orders
FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status)
EXECUTE FUNCTION fn_check_order_transition()
