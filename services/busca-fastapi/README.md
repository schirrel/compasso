# busca-fastapi

Projeção de leitura do catálogo em MongoDB, alimentada por eventos do RabbitMQ
(doc 2, §4.2–4.4 e §6). A API só lê do Mongo; quem escreve é o consumer.

## Rodando

```bash
uv sync
uv run fastapi dev main.py     # API em http://localhost:8000 (docs em /docs)
uv run python consumer.py      # consumer de eventos (processo separado)
```

Via Nx: `pnpm nx run busca:serve`, `pnpm nx run busca:consumer`, `pnpm nx run busca:test`.

## Eventos consumidos

Exchange `eventos` (topic, durable). Fila própria `busca.catalogo`, bindings
`aula.#` e `session.#`. Falhas vão para a DLQ `busca.dlq` (nack sem requeue).
Cada evento tem `id` único; ids já processados ficam na coleção `processed_events`
(idempotência — reentregas são ignoradas).

| Evento | Efeito na projeção |
|---|---|
| `aula.published` | upsert do documento da aula (se `published` e estúdio `approved`) |
| `aula.updated` | reprojeta a aula; remove o documento se deixou de ser visível |
| `session.canceled` | remove a session (`$pull`) do array `sessions` da aula |

Envelope publicado pelo catálogo:

```json
{
  "id": "uuid",
  "type": "aula.published",
  "occurred_at": "2026-11-30T12:00:00+00:00",
  "source": "catalogo",
  "correlation_id": "uuid",
  "payload": { "lesson": {}, "studio": {}, "instructor": {}, "sessions": [] }
}
```

## Endpoints

- `GET /lessons` — filtros: `q` (texto, índice text em português), `city`,
  `category`, `starts_after`, `starts_before`, `price_min`, `price_max`,
  `limit` (≤100), `offset`.
- `GET /lessons/{id}` — documento da aula ou 404.

## Variáveis de ambiente

`DB_USER_NAME`, `DB_PASSWORD`, `DB_HOST` (localhost), `DB_PORT` (27017),
`RABBITMQ_HOST` (localhost), `RABBITMQ_PORT` (5672), `RABBITMQ_USER` (guest),
`RABBITMQ_PASSWORD` (guest), `EVENTS_EXCHANGE` (eventos).

## Testes

```bash
uv run pytest
```

Unitários com Mongo/RabbitMQ mockados — não precisam de Docker.
