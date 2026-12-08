CREATE TABLE trips (
    trip_id     TEXT PRIMARY KEY,
    city        TEXT NOT NULL,
    distance_km DOUBLE PRECISION NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Events waiting to be published: the relay sets published_at
-- once Kafka has confirmed the event
CREATE TABLE outbox (
    id           BIGSERIAL PRIMARY KEY,
    trip_id      TEXT NOT NULL,
    payload      JSONB NOT NULL,
    published_at TIMESTAMPTZ
);
