from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

import main


def make_doc():
    return {
        "_id": 7,
        "title": "Yoga ao amanhecer",
        "category": "yoga",
        "price": 49.9,
        "studio": {
            "id": 3,
            "name": "Studio Sol",
            "city": "Cuiabá",
            "state": "MT",
            "approved": True,
        },
        "instructor": {"id": 5, "name": "Ana"},
        "sessions": [
            {
                "id": 11,
                "starts_at": datetime(2026, 12, 1, 19, 0, tzinfo=timezone.utc),
                "capacity": 12,
                "cancellation_hours": 12,
            }
        ],
        "updated_at": datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc),
    }


def make_client(monkeypatch, docs):
    collection = MagicMock()
    cursor = MagicMock()
    cursor.skip.return_value = cursor
    cursor.limit.return_value = docs
    collection.find.return_value = cursor
    monkeypatch.setattr(main, "lessons_collection", collection)
    return TestClient(main.app), collection


def test_search_serializes_documents(monkeypatch):
    client, _ = make_client(monkeypatch, [make_doc()])
    response = client.get("/lessons")
    assert response.status_code == 200
    body = response.json()
    assert body[0]["id"] == 7
    assert "_id" not in body[0]
    assert body[0]["sessions"][0]["starts_at"] == "2026-12-01T19:00:00+00:00"


def test_search_builds_filters(monkeypatch):
    client, collection = make_client(monkeypatch, [])
    response = client.get(
        "/lessons",
        params={
            "q": "yoga",
            "city": "Cuiabá",
            "category": "yoga",
            "price_min": 10,
            "price_max": 100,
            "starts_after": "2026-12-01T00:00:00Z",
        },
    )
    assert response.status_code == 200
    filters = collection.find.call_args.args[0]
    assert filters["$text"] == {"$search": "yoga"}
    assert filters["studio.city"]["$options"] == "i"
    assert filters["price"] == {"$gte": 10.0, "$lte": 100.0}
    assert filters["sessions.starts_at"]["$gte"] == datetime(
        2026, 12, 1, 0, 0, tzinfo=timezone.utc
    )


def test_get_lesson_found(monkeypatch):
    client, collection = make_client(monkeypatch, [])
    collection.find_one.return_value = make_doc()
    response = client.get("/lessons/7")
    assert response.status_code == 200
    assert response.json()["id"] == 7
    collection.find_one.assert_called_once_with({"_id": 7})


def test_get_lesson_not_found(monkeypatch):
    client, collection = make_client(monkeypatch, [])
    collection.find_one.return_value = None
    response = client.get("/lessons/999")
    assert response.status_code == 404
