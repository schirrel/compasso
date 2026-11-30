from datetime import datetime
from unittest.mock import MagicMock

import pytest
from pymongo.errors import DuplicateKeyError

from handlers import handle_event


class FakeCollection:
    def __init__(self):
        self.docs = {}
        self.calls = []

    def insert_one(self, doc):
        if doc["_id"] in self.docs:
            raise DuplicateKeyError("already processed")
        self.docs[doc["_id"]] = doc

    def delete_one(self, filt):
        self.calls.append(("delete_one", filt))
        self.docs.pop(filt["_id"], None)

    def replace_one(self, filt, doc, upsert=False):
        self.calls.append(("replace_one", filt, doc, upsert))
        self.docs[filt["_id"]] = doc

    def update_one(self, filt, update):
        self.calls.append(("update_one", filt, update))


class FakeDb(dict):
    def __missing__(self, name):
        self[name] = FakeCollection()
        return self[name]


def envelope(event_type, payload, event_id="evt-1"):
    return {
        "id": event_id,
        "type": event_type,
        "occurred_at": "2026-11-30T12:00:00+00:00",
        "source": "catalogo",
        "correlation_id": "corr-1",
        "payload": payload,
    }


def lesson_payload(published=True, approved=True):
    return {
        "lesson": {
            "id": 7,
            "title": "Yoga ao amanhecer",
            "category": "yoga",
            "price": "49.90",
            "published": published,
            "recurring": False,
            "recurrence_in_days": 0,
        },
        "studio": {
            "id": 3,
            "name": "Studio Sol",
            "address": "Rua A, 1",
            "city": "Cuiabá",
            "state": "MT",
            "approved": approved,
        },
        "instructor": {"id": 5, "name": "Ana"},
        "sessions": [
            {
                "id": 11,
                "starts_at": "2026-12-01T19:00:00+00:00",
                "capacity": 12,
                "cancellation_hours": 12,
            }
        ],
    }


def test_lesson_published_upserts_projection():
    db = FakeDb()
    result = handle_event(envelope("lesson.published", lesson_payload()), db)
    assert result == "projected"
    doc = db["lessons"].docs[7]
    assert doc["price"] == 49.9
    assert doc["studio"]["city"] == "Cuiabá"
    assert isinstance(doc["sessions"][0]["starts_at"], datetime)
    assert db["lessons"].calls[0][0] == "replace_one"
    assert db["lessons"].calls[0][3] is True  # upsert


def test_unpublished_lesson_is_removed():
    db = FakeDb()
    handle_event(envelope("lesson.published", lesson_payload()), db)
    result = handle_event(
        envelope("lesson.updated", lesson_payload(published=False), event_id="evt-2"), db
    )
    assert result == "projected"
    assert 7 not in db["lessons"].docs
    assert ("delete_one", {"_id": 7}) in db["lessons"].calls


def test_unapproved_studio_is_removed():
    db = FakeDb()
    handle_event(envelope("lesson.published", lesson_payload(approved=False)), db)
    assert 7 not in db["lessons"].docs


def test_session_canceled_pulls_session():
    db = FakeDb()
    payload = {
        "session": {
            "id": 11,
            "starts_at": "2026-12-01T19:00:00+00:00",
            "capacity": 12,
            "cancellation_hours": 12,
        },
        "lesson": {"id": 7, "title": "Yoga ao amanhecer"},
        "studio": {"id": 3, "name": "Studio Sol"},
    }
    result = handle_event(envelope("session.canceled", payload), db)
    assert result == "session_removed"
    assert db["lessons"].calls == [
        ("update_one", {"_id": 7}, {"$pull": {"sessions": {"id": 11}}})
    ]


def test_duplicate_event_is_skipped():
    db = FakeDb()
    event = envelope("lesson.published", lesson_payload())
    assert handle_event(event, db) == "projected"
    assert handle_event(event, db) == "duplicate"
    assert len(db["lessons"].calls) == 1


def test_unknown_event_type_is_ignored():
    db = FakeDb()
    assert handle_event(envelope("reserva.confirmada", {}), db) == "ignored"
    assert db["lessons"].calls == []


def test_failure_releases_idempotency_claim():
    db = FakeDb()
    db["lessons"].replace_one = MagicMock(side_effect=RuntimeError("boom"))
    with pytest.raises(RuntimeError):
        handle_event(envelope("lesson.published", lesson_payload()), db)
    assert "evt-1" not in db["processed_events"].docs
