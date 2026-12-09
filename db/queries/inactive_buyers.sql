SELECT
    u.user_id,
    u.name,
    u.surname,
    u.phone_number,
    u.address
FROM users u
LEFT JOIN orders o ON o.user_id = u.user_id
WHERE o.order_id IS NULL
ORDER BY u.user_id ASC
