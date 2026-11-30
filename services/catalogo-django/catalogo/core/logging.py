# catalogo/core/logging.py
import structlog
from .correlation import get_correlation_id

def add_correlation_id(logger, method_name, event_dict):
    event_dict["correlation_id"] = get_correlation_id()
    return event_dict

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        add_correlation_id,                          # ← injeta o ID
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.make_filtering_bound_logger(0),
)