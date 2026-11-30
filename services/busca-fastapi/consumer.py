import json
import logging

import pika

from config import broker
from config.database import db
from handlers import handle_event

logger = logging.getLogger("busca.consumer")


def ensure_indexes() -> None:
    lessons = db["lessons"]
    lessons.create_index(
        [
            ("title", "text"),
            ("category", "text"),
            ("studio.name", "text"),
            ("studio.city", "text"),
        ],
        default_language="portuguese",
    )
    lessons.create_index("studio.city")
    lessons.create_index("category")
    lessons.create_index("sessions.starts_at")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    ensure_indexes()

    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host=broker.RABBITMQ_HOST,
            port=broker.RABBITMQ_PORT,
            credentials=pika.PlainCredentials(
                broker.RABBITMQ_USER, broker.RABBITMQ_PASSWORD
            ),
            heartbeat=600,
            blocked_connection_timeout=300,
        )
    )
    channel = connection.channel()
    channel.exchange_declare(
        exchange=broker.EVENTS_EXCHANGE, exchange_type="topic", durable=True
    )
    channel.queue_declare(queue=broker.DLQ_NAME, durable=True)
    channel.queue_declare(
        queue=broker.QUEUE_NAME,
        durable=True,
        arguments={
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": broker.DLQ_NAME,
        },
    )
    for routing_key in broker.BINDINGS:
        channel.queue_bind(
            queue=broker.QUEUE_NAME,
            exchange=broker.EVENTS_EXCHANGE,
            routing_key=routing_key,
        )
    channel.basic_qos(prefetch_count=10)

    def on_message(channel, method, properties, body):
        try:
            envelope = json.loads(body)
            result = handle_event(envelope, db)
            logger.info(
                "event handled type=%s id=%s result=%s",
                envelope.get("type"),
                envelope.get("id"),
                result,
            )
            channel.basic_ack(method.delivery_tag)
        except Exception:
            logger.exception("event failed, sending to DLQ body=%s", body)
            channel.basic_nack(method.delivery_tag, requeue=False)

    channel.basic_consume(queue=broker.QUEUE_NAME, on_message_callback=on_message)
    logger.info(
        "busca consumer listening queue=%s exchange=%s bindings=%s",
        broker.QUEUE_NAME,
        broker.EVENTS_EXCHANGE,
        broker.BINDINGS,
    )
    try:
        channel.start_consuming()
    except KeyboardInterrupt:
        channel.stop_consuming()
    finally:
        connection.close()


if __name__ == "__main__":
    main()
