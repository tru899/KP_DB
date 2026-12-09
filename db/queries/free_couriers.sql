SELECT
    c.courier_id,
    c.name AS courier_name,
    c.phone_number
FROM couriers c
WHERE c.is_active = true
  AND NOT EXISTS (
      SELECT 1
      FROM orders o
      WHERE o.courier_id = c.courier_id
        AND o.status = 'delivering'
  )
ORDER BY c.courier_id
