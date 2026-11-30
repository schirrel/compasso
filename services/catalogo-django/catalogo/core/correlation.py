import uuid
from contextvars import ContextVar

correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default=None)

HEADER_NAME = "X-Correlation-Id"
HEADER_NAME_FORMATED = f"{HEADER_NAME.upper().replace('-', '_')}"


def get_correlation_id() -> str:
    value = correlation_id_var.get()
    if not value:
        value = str(uuid.uuid4())
        correlation_id_var.set(value)
    return value


def set_correlation_id(value: str | None) -> None:
    correlation_id_var.set(value or str(uuid.uuid4()))