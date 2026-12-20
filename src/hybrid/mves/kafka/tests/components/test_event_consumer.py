import os
import signal

from confluent_kafka import Message

from src.components.event_consumer import EventConsumer
from src.components.event_producer import EventProducer

EVENTS = [("first", "a@example.com"), ("second", "b@example.com")]


def test_event_consumer(topic):
    producer = EventProducer()
    for key, value in EVENTS:
        producer.publish(key, value)

    received: list[Message] = []
    consumer = EventConsumer()
    count = consumer.consume(received.append, limit=len(EVENTS))
    consumer.close()

    assert count == len(EVENTS)
    assert [m.key().decode() for m in received] == [k for k, _ in EVENTS]


def test_event_consumer_stops_on_timeout(topic):
    consumer = EventConsumer()
    count = consumer.consume(fail_on_message, limit=1, timeout=5.0)
    consumer.close()

    assert count == 0


def test_event_consumer_stops_on_sigterm(topic):
    producer = EventProducer()
    for key, value in EVENTS:
        producer.publish(key, value)

    received: list[Message] = []

    def stop_at_first(message: Message) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        received.append(message)

    consumer = EventConsumer()
    count = consumer.consume(stop_at_first)
    consumer.close()

    # The current message is finished and the next one is not started
    assert count == 1
    assert len(received) == 1


def fail_on_message(message: Message) -> None:
    raise AssertionError(f"Unexpected message: {message.key()}")
