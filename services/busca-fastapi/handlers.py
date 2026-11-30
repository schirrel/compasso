import logging
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from models.session_model import LessonPayload

logger = logging.getLogger("busca.handlers")

LESSON_EVENTS = ("lesson.published", "lesson.updated")


def handle_event(envelope: dict, db) -> str:
    event_id = envelope["id"]
    processed = db["processed_events"]
    try:
        processed.insert_one(
            {
                "_id": event_id,
                "type": envelope["type"],
                "processed_at": datetime.now(timezone.utc),
            }
        )
    except DuplicateKeyError:
        return "duplicate"

    try:
        event_type = envelope["type"]
        if event_type in LESSON_EVENTS:
            _project_lesson(db["lessons"], envelope["payload"])
            return "projected"
        if event_type == "session.canceled":
            payload = envelope["payload"]
            db["lessons"].update_one(
                {"_id": payload["lesson"]["id"]},
                {"$pull": {"sessions": {"id": payload["session"]["id"]}}},
            )
            return "session_removed"
        return "ignored"
    except Exception:
        processed.delete_one({"_id": event_id})  # libera o id para reprocessar na reentrega
        raise


def _project_lesson(collection, payload: dict) -> None:
    data = LessonPayload.model_validate(payload)
    lesson, studio = data.lesson, data.studio
    if not (lesson.published and studio.approved):
        collection.delete_one({"_id": lesson.id})
        return
    collection.replace_one(
        {"_id": lesson.id},
        {
            "_id": lesson.id,
            "title": lesson.title,
            "category": lesson.category,
            "price": float(lesson.price),
            "studio": studio.model_dump(),
            "instructor": data.instructor.model_dump(),
            "sessions": [session.model_dump() for session in data.sessions],
            "updated_at": datetime.now(timezone.utc),
        },
        upsert=True,
    )
