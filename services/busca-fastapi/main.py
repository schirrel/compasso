import re
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query

from config.database import lessons_collection

app = FastAPI(title="Compasso Busca")


@app.get("/")
def root():
    return {"message": "Busca API"}


@app.get("/lessons")
def search_lessons(
    q: str | None = None,
    city: str | None = None,
    category: str | None = None,
    starts_after: datetime | None = None,
    starts_before: datetime | None = None,
    price_min: float | None = None,
    price_max: float | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    filters: dict = {}
    if q:
        filters["$text"] = {"$search": q}
    if city:
        filters["studio.city"] = {"$regex": f"^{re.escape(city)}$", "$options": "i"}
    if category:
        filters["category"] = {"$regex": f"^{re.escape(category)}$", "$options": "i"}
    if starts_after or starts_before:
        window = {}
        if starts_after:
            window["$gte"] = starts_after
        if starts_before:
            window["$lte"] = starts_before
        filters["sessions.starts_at"] = window
    if price_min is not None or price_max is not None:
        price = {}
        if price_min is not None:
            price["$gte"] = price_min
        if price_max is not None:
            price["$lte"] = price_max
        filters["price"] = price

    docs = lessons_collection.find(filters).skip(offset).limit(limit)
    return [_serialize(doc) for doc in docs]


@app.get("/lessons/{lesson_id}")
def get_lesson(lesson_id: int):
    doc = lessons_collection.find_one({"_id": lesson_id})
    if doc is None:
        raise HTTPException(status_code=404, detail="Lesson not found")
    return _serialize(doc)


def _serialize(doc: dict) -> dict:
    result = dict(doc)
    result["id"] = result.pop("_id")
    result["sessions"] = [dict(session) for session in result.get("sessions", [])]
    for session in result["sessions"]:
        starts_at = session.get("starts_at")
        if isinstance(starts_at, datetime):
            session["starts_at"] = starts_at.isoformat()
    updated_at = result.get("updated_at")
    if isinstance(updated_at, datetime):
        result["updated_at"] = updated_at.isoformat()
    return result
