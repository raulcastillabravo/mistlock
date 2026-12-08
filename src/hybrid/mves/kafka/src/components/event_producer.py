import os
from typing import Optional

from confluent_kafka import KafkaError, KafkaException, Message, Producer


class EventProducer:
    _topic: str = None
    _producer: Producer = None

    def __init__(self) -> None:
        self._topic = os.getenv("KAFKA_TOPIC")
        self._producer = Producer(
            {"bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP_SERVERS")}
        )

    def publish(
        self, key: str, value: str, headers: Optional[dict] = None
    ) -> None:
        """Publishes and waits until Kafka confirms it, or raises."""
        errors: list[KafkaError] = []

        def on_delivery(error: KafkaError, _: Message) -> None:
            if error:
                errors.append(error)

        self._producer.produce(
            self._topic, key=key, value=value,
            headers=headers, on_delivery=on_delivery,
        )
        self._producer.flush()
        if errors:
            raise KafkaException(errors[0])
