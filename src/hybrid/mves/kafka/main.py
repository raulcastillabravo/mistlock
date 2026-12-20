import argparse
import time
import uuid
from functools import partial
from typing import Optional

from confluent_kafka import Message
from dotenv import load_dotenv

from src.components.event_consumer import EventConsumer
from src.components.event_producer import EventProducer

load_dotenv()


def publish_trips(count: int) -> None:
    producer = EventProducer()

    for _ in range(count):
        # Unique keys spread the trips evenly across the partitions
        trip_id = f"trip-{uuid.uuid4().hex[:8]}"
        producer.publish(trip_id, trip_id)
    print(f"✓ Produced {count} trips")


def consume_trips(delay: float, limit: Optional[int] = None) -> None:
    consumer = EventConsumer()

    print("--- Consuming trips ---")
    try:
        # A short timeout, to notice SIGTERM soon when there are no trips
        consumer.consume(
            partial(process_trip, delay=delay),
            limit=limit,
            timeout=1.0 if limit is None else 10.0,
        )
    except KeyboardInterrupt:
        pass
    finally:
        consumer.close()
    print("✓ Stopped consuming")


def process_trip(message: Message, delay: float) -> None:
    """Simulates the time each trip takes to be processed."""
    time.sleep(delay)
    print(f"✓ [partition {message.partition()}] {message.value().decode()}")


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("-p", "--publish", action="store_true",
                      help="Only publish trips")
    mode.add_argument("-c", "--consume", action="store_true",
                      help="Only consume trips")
    parser.add_argument("-n", "--count", type=int, default=10,
                        help="Number of trips to publish")
    parser.add_argument("--delay", type=float, default=0,
                        help="Seconds each trip takes to be processed")
    args = parser.parse_args()

    if not args.consume:
        publish_trips(args.count)

    if not args.publish:
        consume_trips(args.delay, limit=None if args.consume else args.count)


if __name__ == "__main__":
    main()
