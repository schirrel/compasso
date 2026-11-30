import os

from dotenv import load_dotenv

load_dotenv()

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "guest")

EVENTS_EXCHANGE = os.getenv("EVENTS_EXCHANGE", "eventos")
QUEUE_NAME = "busca.catalogo"
DLQ_NAME = "busca.dlq"
BINDINGS = ("lesson.#", "session.#")
