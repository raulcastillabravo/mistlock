import argparse
import json
import os
import random
import time
import uuid
from typing import Optional

from confluent_kafka import Message
from dotenv import load_dotenv

from src.components.event_consumer import EventConsumer
from src.components.event_producer import EventProducer
from src.components.trip_repository import TripRepository

load_dotenv()

CITIES = ["madrid", "barcelona", "lisboa"]


def build_trip() -> dict:
    return {
        "trip_id": f"trip-{uuid.uuid4().hex[:8]}",
        "city": random.choice(CITIES),
        "distance_km": round(random.uniform(1, 25), 1),
    }


def dual_write(count: int, crash_at: Optional[int]) -> None:
    """Saves each trip in Postgres and then publishes it to Kafka: two
    separate writes, with nothing that keeps them together."""
    repository = TripRepository()
    producer = EventProducer()

    for number in range(count):
        trip = build_trip()
        with repository.transaction():
            repository.insert_trip(trip)
        print(f"✓ Saved {trip['trip_id']} in Postgres")

        if number == crash_at:
            print("💥 Crash between the two writes")
            os._exit(1)

        producer.publish(trip["trip_id"], json.dumps(trip))
        print(f"✓ Published {trip['trip_id']} to Kafka")


def outbox(count: int, crash_at: Optional[int]) -> None:
    """Saves each trip and its event in one transaction. The relay
    publishes the event later."""
    repository = TripRepository()

    for number in range(count):
        trip = build_trip()
        with repository.transaction():
            repository.insert_trip(trip)
            repository.insert_event(trip)
            if number == crash_at:
                print("💥 Crash before the commit")
                os._exit(1)
        print(f"✓ Saved {trip['trip_id']} and its event in Postgres")


def relay(crash_at: Optional[int]) -> None:
    """Publishes the pending outbox events to Kafka, forever. An event is
    marked as published only after Kafka confirms it."""
    repository = TripRepository()
    producer = EventProducer()
    published = 0

    print("--- Relaying the outbox ---")
    while True:
        for event_id, trip_id, payload in repository.pending_events():
            headers = {"id": str(event_id)}
            producer.publish(trip_id, json.dumps(payload), headers)
            print(f"✓ Published {trip_id} (event {event_id})")

            if published == crash_at:
                print("💥 Crash before marking the event as published")
                os._exit(1)

            repository.mark_published(event_id)
            published += 1
        time.sleep(1)


def consume() -> None:
    consumer = EventConsumer(os.getenv("KAFKA_GROUP_ID"))

    def print_trip(message: Message) -> None:
        headers = {k: v.decode() for k, v in message.headers() or []}
        print(f"✓ {message.value().decode()} {headers}")

    print("--- Consuming trips ---")
    try:
        consumer.consume(print_trip)
    except KeyboardInterrupt:
        print("\n✓ Stopped consuming")
    finally:
        consumer.close()


def check() -> None:
    """Compares the trips in Postgres with the events in Kafka."""
    events: list[str] = []
    # A new group reads the whole topic from the start
    consumer = EventConsumer(f"check-{uuid.uuid4().hex[:8]}")
    consumer.consume(
        lambda message: events.append(json.loads(message.value())["trip_id"]),
        timeout=5.0,
        stop_idle=True,
    )
    consumer.close()

    saved = TripRepository().trip_ids()
    missing = sorted(saved - set(events))
    duplicated = sorted({e for e in events if events.count(e) > 1})
    print(f"✓ {len(saved)} trips in Postgres, {len(events)} events in Kafka")
    print(f"{'✗' if missing else '✓'} Without event: {missing}")
    print(f"{'✗' if duplicated else '✓'} Duplicated: {duplicated}")


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dual-write", action="store_true",
                      help="Save in Postgres, then publish to Kafka")
    mode.add_argument("--outbox", action="store_true",
                      help="Save the trip and its event in one transaction")
    mode.add_argument("--relay", action="store_true",
                      help="Publish the outbox events to Kafka")
    mode.add_argument("-c", "--consume", action="store_true",
                      help="Consume the trips topic")
    mode.add_argument("--check", action="store_true",
                      help="Find trips in Postgres without an event")
    parser.add_argument("-n", "--count", type=int, default=3,
                        help="Number of trips to create")
    parser.add_argument("--crash-at", type=int,
                        help="Kill the process at this trip or event")
    args = parser.parse_args()

    if args.outbox:
        outbox(args.count, args.crash_at)
    elif args.relay:
        relay(args.crash_at)
    elif args.consume:
        consume()
    elif args.check:
        check()
    else:
        # Default: the dual write, which needs no relay
        dual_write(args.count, args.crash_at)
        check()


if __name__ == "__main__":
    main()
