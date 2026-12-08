import json
import os
from contextlib import AbstractContextManager

import psycopg


class TripRepository:
    _connection: psycopg.Connection = None

    def __init__(self) -> None:
        self._connection = psycopg.connect(
            host=os.getenv("POSTGRES_HOST"),
            port=os.getenv("POSTGRES_PORT"),
            user=os.getenv("POSTGRES_USER"),
            password=os.getenv("POSTGRES_PASSWORD"),
            dbname=os.getenv("POSTGRES_DB"),
            autocommit=True,
        )

    def transaction(self) -> AbstractContextManager:
        """Everything inside commits together or not at all."""
        return self._connection.transaction()

    def insert_trip(self, trip: dict) -> None:
        self._connection.execute(
            "INSERT INTO trips (trip_id, city, distance_km) "
            "VALUES (%(trip_id)s, %(city)s, %(distance_km)s)",
            trip,
        )

    def insert_event(self, trip: dict) -> None:
        """Writes the event to the outbox table, to be published later."""
        self._connection.execute(
            "INSERT INTO outbox (trip_id, payload) VALUES (%s, %s)",
            (trip["trip_id"], json.dumps(trip)),
        )

    def pending_events(self) -> list[tuple[int, str, dict]]:
        """Returns (id, trip_id, payload) of the unpublished events."""
        return self._connection.execute(
            "SELECT id, trip_id, payload FROM outbox "
            "WHERE published_at IS NULL ORDER BY id"
        ).fetchall()

    def mark_published(self, event_id: int) -> None:
        self._connection.execute(
            "UPDATE outbox SET published_at = now() WHERE id = %s",
            (event_id,),
        )

    def trip_ids(self) -> set[str]:
        rows = self._connection.execute("SELECT trip_id FROM trips")
        return {trip_id for (trip_id,) in rows}

    def close(self) -> None:
        self._connection.close()
