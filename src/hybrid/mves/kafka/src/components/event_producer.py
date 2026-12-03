import json
import os
from typing import Optional, Union

from confluent_kafka import Producer


class EventProducer:
    _producer: Producer = None

    def __init__(self) -> None:
        self._producer = Producer(
            {"bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP_SERVERS")}
        )

    def publish(
        self,
        topic: str,
        key: str,
        value: Union[dict, bytes],
        headers: Optional[dict] = None,
    ) -> None:
        """Publishes `value`: a dict is serialized to JSON, bytes are
        forwarded as they are."""
        if isinstance(value, dict):
            value = json.dumps(value)
        self._producer.produce(topic, key=key, value=value, headers=headers)
        # Serves delivery reports so the local buffer does not fill up
        self._producer.poll(0)

    def flush(self) -> None:
        self._producer.flush()
