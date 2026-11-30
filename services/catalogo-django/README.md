# catalogo-django

Catálogo e parceiros: estúdios, instrutores, lessons e sessions (Django 6 + DRF,
PostgreSQL). APIs públicas read-only (só estúdios aprovados e lessons publisheds)
e APIs `/manage` escopadas ao dono (`owner_id` do JWT da Identidade).

## Rodando

```bash
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

Via Nx: `pnpm nx run catalogo:serve`, `pnpm nx run catalogo:test`.

## Eventos publicados

Exchange topic `eventos` no RabbitMQ (doc 2, §4.3). Routing key = nome do evento.
Envelope: `id` (uuid, idempotência), `type`, `occurred_at`, `source`,
`correlation_id`, `payload`. Headers AMQP: `correlation_id`, `x-source`.

| Evento | Quando |
|---|---|
| `lesson.published` | lesson criada com `published=true` ou `published` mudou de false→true |
| `lesson.updated` | lesson visível atualizada, session criada/updated, ou lesson despublished |
| `session.canceled` | session removida (`DELETE /manage/sessions/{id}`) |

O payload de `lesson.*` é a projeção completa da lesson (lesson + studio + instructor
+ sessions); `session.canceled` leva a session removida + ids de lesson/estúdio.
Se o broker estiver fora do ar, a escrita na API continua e o erro é logado
(`event_publish_failed`) — a projeção de leitura converge no próximo evento.

Configuração: `RABBITMQ_HOST`, `RABBITMQ_PORT`, `RABBITMQ_USER`,
`RABBITMQ_PASSWORD`, `EVENTS_EXCHANGE` (defaults localhost:5672, guest/guest,
`eventos`).
