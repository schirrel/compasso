from datetime import datetime

from pydantic import BaseModel


class SessionDoc(BaseModel):
    id: int
    starts_at: datetime
    capacity: int
    cancellation_hours: int


class StudioRef(BaseModel):
    id: int
    name: str
    address: str | None = None
    city: str
    state: str
    approved: bool


class InstructorRef(BaseModel):
    id: int
    name: str


class LessonInfo(BaseModel):
    id: int
    title: str
    category: str
    price: str
    published: bool
    recurring: bool = False
    recurrence_in_days: int = 0


class LessonPayload(BaseModel):
    lesson: LessonInfo
    studio: StudioRef
    instructor: InstructorRef
    sessions: list[SessionDoc] = []
