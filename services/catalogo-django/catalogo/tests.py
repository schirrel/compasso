import json
import uuid
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pika
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase

from .core import events
from .core.correlation import correlation_id_var, get_correlation_id, set_correlation_id
from .core.middleware import CorrelationIdMiddleware


def make_lesson(published=True, approved=True):
    session = SimpleNamespace(
        id=11,
        starts_at=datetime(2026, 12, 1, 19, 0, tzinfo=dt_timezone.utc),
        capacity=12,
        cancellation_hours=12,
    )
    sessions = MagicMock()
    sessions.all.return_value = [session]
    return SimpleNamespace(
        id=7,
        title="Yoga ao amanhecer",
        category="yoga",
        price=Decimal("49.90"),
        published=published,
        recurring=False,
        recurrence_in_days=0,
        studio=SimpleNamespace(
            id=3, name="Studio Sol", address="Rua A, 1",
            city="Cuiabá", state="MT", approved=approved,
        ),
        instructor=SimpleNamespace(id=5, name="Ana"),
        sessions=sessions,
    )


class CorrelationTests(SimpleTestCase):
    def setUp(self):
        correlation_id_var.set(None)

    def test_generates_when_missing(self):
        value = get_correlation_id()
        uuid.UUID(value)
        self.assertEqual(get_correlation_id(), value)

    def test_keeps_explicit_value(self):
        set_correlation_id("req-42")
        self.assertEqual(get_correlation_id(), "req-42")

    def test_none_regenerates(self):
        set_correlation_id("req-42")
        set_correlation_id(None)
        self.assertNotEqual(get_correlation_id(), "req-42")


class MiddlewareTests(SimpleTestCase):
    def setUp(self):
        correlation_id_var.set(None)
        self.middleware = CorrelationIdMiddleware(lambda request: HttpResponse("ok"))

    def test_propagates_incoming_header(self):
        request = RequestFactory().get("/", HTTP_X_CORRELATION_ID="req-42")
        response = self.middleware(request)
        self.assertEqual(response["X-Correlation-Id"], "req-42")

    def test_generates_when_absent(self):
        response = self.middleware(RequestFactory().get("/"))
        uuid.UUID(response["X-Correlation-Id"])


class PublishEventTests(SimpleTestCase):
    def setUp(self):
        correlation_id_var.set(None)

    @patch("catalogo.core.events.pika.BlockingConnection")
    def test_envelope_and_properties(self, blocking):
        set_correlation_id("corr-1")
        channel = blocking.return_value.channel.return_value

        events.publish_event("lesson.published", {"lesson": {"id": 7}})

        channel.exchange_declare.assert_called_once_with(
            exchange="eventos", exchange_type="topic", durable=True
        )
        kwargs = channel.basic_publish.call_args.kwargs
        self.assertEqual(kwargs["exchange"], "eventos")
        self.assertEqual(kwargs["routing_key"], "lesson.published")

        envelope = json.loads(kwargs["body"])
        self.assertEqual(envelope["type"], "lesson.published")
        self.assertEqual(envelope["source"], "catalogo")
        self.assertEqual(envelope["correlation_id"], "corr-1")
        self.assertEqual(envelope["payload"], {"lesson": {"id": 7}})
        uuid.UUID(envelope["id"])

        properties = kwargs["properties"]
        self.assertEqual(properties.message_id, envelope["id"])
        self.assertEqual(properties.delivery_mode, 2)
        self.assertEqual(properties.content_type, "application/json")
        self.assertEqual(
            properties.headers, {"correlation_id": "corr-1", "x-source": "catalogo"}
        )
        blocking.return_value.close.assert_called_once()

    @patch(
        "catalogo.core.events.pika.BlockingConnection",
        side_effect=pika.exceptions.AMQPConnectionError,
    )
    def test_broker_down_does_not_raise(self, blocking):
        events.publish_event("lesson.published", {"lesson": {"id": 7}})


class PayloadTests(SimpleTestCase):
    def test_lesson_payload_shape(self):
        payload = events.lesson_payload(make_lesson())
        self.assertEqual(payload["lesson"]["price"], "49.90")
        self.assertTrue(payload["studio"]["approved"])
        self.assertEqual(payload["instructor"], {"id": 5, "name": "Ana"})
        self.assertEqual(
            payload["sessions"],
            [
                {
                    "id": 11,
                    "starts_at": "2026-12-01T19:00:00+00:00",
                    "capacity": 12,
                    "cancellation_hours": 12,
                }
            ],
        )

    def test_session_canceled_payload_shape(self):
        lesson = make_lesson()
        session = lesson.sessions.all.return_value[0]
        session.lesson = lesson
        payload = events.session_canceled_payload(session)
        self.assertEqual(payload["session"]["id"], 11)
        self.assertEqual(payload["lesson"], {"id": 7, "title": "Yoga ao amanhecer"})
        self.assertEqual(payload["studio"], {"id": 3, "name": "Studio Sol"})

    @patch("catalogo.core.events.publish_event")
    def test_helpers_use_contract_event_types(self, publish):
        lesson = make_lesson()
        events.publish_lesson_published(lesson)
        events.publish_lesson_updated(lesson)
        self.assertEqual(publish.call_args_list[0].args[0], "lesson.published")
        self.assertEqual(publish.call_args_list[1].args[0], "lesson.updated")

        session = lesson.sessions.all.return_value[0]
        session.lesson = lesson
        events.publish_session_canceled(session)
        self.assertEqual(publish.call_args_list[2].args[0], "session.canceled")
