WITH expiring_batches AS (
    SELECT
        sb.batch_id,
        sb.shop_id,
        s.name AS shop_name,
        sb.item_id,
        i.name AS item_name,
        fd.color,
        sb.qty_on_hand,
        sb.received_at,
        sb.expires_at,
        ROUND(EXTRACT(EPOCH FROM (sb.expires_at - now())) / 3600.0, 1) AS hours_left
    FROM stock_batches sb
    INNER JOIN shops s ON s.shop_id = sb.shop_id
    INNER JOIN items i ON i.item_id = sb.item_id
    INNER JOIN flower_details fd ON fd.item_id = i.item_id
    WHERE sb.qty_on_hand > 0
      AND sb.expires_at > now()
      AND sb.expires_at <= (now() + INTERVAL '48 hours')
)
SELECT
    shop_name,
    item_name,
    color,
    SUM(qty_on_hand) AS total_expiring_qty,
    MIN(hours_left) AS min_hours_left
FROM expiring_batches
GROUP BY shop_name, item_name, color
ORDER BY min_hours_left ASC
