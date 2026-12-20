import os
import signal
from typing import Callable, Optional

from confluent_kafka import Consumer, KafkaException, Message, TopicPartition
from dotenv import load_dotenv


class EventConsumer:
    _consumer: Consumer = None
    _running: bool = False

    def __init__(self) -> None:
        load_dotenv()
        self._consumer = Consumer(
            {
                "bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP_SERVERS"),
                "group.id": os.getenv("KAFKA_GROUP_ID"),
                "auto.offset.reset": "earliest",
            }
        )
        self._consumer.subscribe(
            [os.getenv("KAFKA_TOPIC")],
            on_assign=self._on_assign,
            on_revoke=self._on_revoke,
        )

    def consume(
        self,
        handler: Callable[[Message], None],
        limit: Optional[int] = None,
        timeout: float = 10.0,
    ) -> int:
        """Consumes messages until `limit` is reached (forever if None).

        On SIGTERM, the signal Kubernetes sends to stop a pod, it finishes
        the current message and returns.
        """
        count = 0
        self._running = True
        previous_handler = signal.signal(signal.SIGTERM, self._stop)

        try:
            while self._running and (limit is None or count < limit):
                # poll returns None if no message arrives before the timeout
                message = self._consumer.poll(timeout)

                if message is None:
                    if limit is None:
                        continue
                    break

                if message.error():
                    raise KafkaException(message.error())

                handler(message)
                count += 1
        finally:
            signal.signal(signal.SIGTERM, previous_handler)

        return count

    def close(self) -> None:
        self._consumer.close()

    def _stop(self, signum: int, frame: object) -> None:
        print("⏹ SIGTERM received: finishing the current message")
        self._running = False

    def _on_assign(
        self, consumer: Consumer, partitions: list[TopicPartition]
    ) -> None:
        print(f"⇢ Assigned partitions: {[p.partition for p in partitions]}")

    def _on_revoke(
        self, consumer: Consumer, partitions: list[TopicPartition]
    ) -> None:
        print(f"⇠ Revoked partitions: {[p.partition for p in partitions]}")
