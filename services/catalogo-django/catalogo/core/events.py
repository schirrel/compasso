import json
import uuid

import pika
import structlog
from django.conf import settings
from django.utils import timezone

from .correlation import get_correlation_id

logger = structlog.get_logger(__name__)

SOURCE = "catalogo"


def publish_event(event_type: str, payload: dict) -> None:
    event = {
        "id": str(uuid.uuid4()),
        "type": event_type,
        "occurred_at": timezone.now().isoformat(),
        "source": SOURCE,
        "correlation_id": get_correlation_id(),
        "payload": payload,
    }
    try:
        connection = pika.BlockingConnection(
            pika.ConnectionParameters(
                host=settings.RABBITMQ_HOST,
                port=settings.RABBITMQ_PORT,
                credentials=pika.PlainCredentials(
                    settings.RABBITMQ_USER, settings.RABBITMQ_PASSWORD
                ),
                connection_attempts=2,
                retry_delay=1,
                socket_timeout=5,
                blocked_connection_timeout=5,
            )
        )
        try:
            channel = connection.channel()
            channel.exchange_declare(
                exchange=settings.EVENTS_EXCHANGE, exchange_type="topic", durable=True
            )
            channel.basic_publish(
                exchange=settings.EVENTS_EXCHANGE,
                routing_key=event_type,
                body=json.dumps(event),
                properties=pika.BasicProperties(
                    content_type="application/json",
                    delivery_mode=2,
                    message_id=event["id"],
                    headers={
                        "correlation_id": event["correlation_id"],
                        "x-source": SOURCE,
                    },
                ),
            )
        finally:
            connection.close()
    except (pika.exceptions.AMQPError, OSError):
        # Broker fora do ar não pode derrubar a escrita no catálogo; o evento se perde
        # e a projeção de leitura fica para trás até o próximo evento da mesma lesson.
        logger.error("event_publish_failed", event_type=event_type, event_id=event["id"])


def lesson_payload(lesson) -> dict:
    studio = lesson.studio
    return {
        "lesson": {
            "id": lesson.id,
            "title": lesson.title,
            "category": lesson.category,
            "price": str(lesson.price),
            "published": lesson.published,
            "recurring": lesson.recurring,
            "recurrence_in_days": lesson.recurrence_in_days,
        },
        "studio": {
            "id": studio.id,
            "name": studio.name,
            "address": studio.address,
            "city": studio.city,
            "state": studio.state,
            "approved": studio.approved,
        },
        "instructor": {"id": lesson.instructor.id, "name": lesson.instructor.name},
        "sessions": [
            {
                "id": session.id,
                "starts_at": session.starts_at.isoformat(),
                "capacity": session.capacity,
                "cancellation_hours": session.cancellation_hours,
            }
            for session in lesson.sessions.all()
        ],
    }


def session_canceled_payload(session) -> dict:
    lesson = session.lesson
    return {
        "session": {
            "id": session.id,
            "starts_at": session.starts_at.isoformat(),
            "capacity": session.capacity,
            "cancellation_hours": session.cancellation_hours,
        },
        "lesson": {"id": lesson.id, "title": lesson.title},
        "studio": {"id": lesson.studio.id, "name": lesson.studio.name},
    }


def publish_lesson_published(lesson) -> None:
    publish_event("lesson.published", lesson_payload(lesson))


def publish_lesson_updated(lesson) -> None:
    publish_event("lesson.updated", lesson_payload(lesson))


def publish_session_canceled(session) -> None:
    publish_event("session.canceled", session_canceled_payload(session))
