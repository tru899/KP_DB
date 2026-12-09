WITH item_sales AS (

    SELECT
        i.item_id,
        i.name AS item_name,
        i.type AS item_type,
        COALESCE(SUM(oic.quantity * oi.quantity), 0) AS total_units_sold,
        COALESCE(SUM(oic.quantity * oi.quantity * ip.price), 0.0) AS estimated_sales_revenue
    FROM items i
    INNER JOIN order_item_components oic ON oic.item_id = i.item_id
    INNER JOIN order_items oi ON oi.order_item_id = oic.order_item_id
    INNER JOIN orders o ON o.order_id = oi.order_id
    LEFT JOIN item_prices ip ON ip.item_id = i.item_id AND ip.shop_id = o.shop_id AND ip.valid_from <= o.created_at AND (ip.valid_to IS NULL OR o.created_at < ip.valid_to)
    WHERE o.status = 'delivered'
    GROUP BY i.item_id, i.name, i.type
),
sales_with_shares AS (

    SELECT
        item_id,
        item_name,
        item_type,
        total_units_sold,
        estimated_sales_revenue,
        ROUND((estimated_sales_revenue / NULLIF(SUM(estimated_sales_revenue) OVER(), 0) * 100.0)::numeric, 2) AS share_pct,
        ROUND(
            (SUM(estimated_sales_revenue) OVER(ORDER BY estimated_sales_revenue DESC, item_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) / NULLIF(SUM(estimated_sales_revenue) OVER(), 0) * 100.0)::numeric,
            2
        ) AS cumulative_share_pct
    FROM item_sales
),
abc_classified AS (

    SELECT
        *,
        CASE WHEN cumulative_share_pct <= 80.0 THEN 'A (Высокая ценность)' WHEN cumulative_share_pct <= 95.0 THEN 'B (Средняя ценность)' ELSE 'C (Низкая ценность / штучный товар)' END AS abc_category
    FROM sales_with_shares
),
stock_loss_stats AS (

    SELECT
        sb.item_id,
        SUM(sb.qty_initial) AS total_supplied_qty,
        SUM(sb.qty_on_hand) AS current_on_hand_qty,
        SUM(CASE WHEN sb.expires_at < now() THEN sb.qty_on_hand ELSE 0 END) AS expired_waste_qty
    FROM stock_batches sb
    GROUP BY sb.item_id
)

SELECT
    abc.item_id,
    abc.item_name,
    abc.item_type,
    abc.total_units_sold,
    abc.estimated_sales_revenue,
    abc.share_pct,
    abc.cumulative_share_pct,
    abc.abc_category,
    COALESCE(sls.total_supplied_qty, 0) AS total_supplied_qty,
    COALESCE(sls.current_on_hand_qty, 0) AS current_on_hand_qty,
    COALESCE(sls.expired_waste_qty, 0) AS expired_waste_qty,
    ROUND(
        COALESCE(sls.expired_waste_qty::numeric / NULLIF(sls.total_supplied_qty, 0) * 100.0, 0.0),
        2
    ) AS waste_loss_percentage
FROM abc_classified abc
LEFT JOIN stock_loss_stats sls ON sls.item_id = abc.item_id
ORDER BY abc.estimated_sales_revenue DESC
