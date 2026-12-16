BEGIN;

CREATE TABLE IF NOT EXISTS order_requests (
    user_id BIGINT NOT NULL REFERENCES users(user_id),
    request_key UUID NOT NULL,
    request_hash BYTEA NOT NULL CHECK (octet_length(request_hash) = 32),
    order_id BIGINT NOT NULL UNIQUE REFERENCES orders(order_id) ON DELETE CASCADE,
    response JSONB NOT NULL,
    PRIMARY KEY (user_id, request_key)
);

GRANT SELECT, INSERT ON order_requests TO flower_app;

COMMIT
