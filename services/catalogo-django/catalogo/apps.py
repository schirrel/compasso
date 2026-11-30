from django.apps import AppConfig


class CatalogoConfig(AppConfig):
    name = 'catalogo'

    def ready(self):
        from .core import logging  # noqa: F401 — import configure structlog processors
