# SportStat — архитектура лабораторной №4

## Идея

Спортсмен добавляет сведения о **состоявшейся** тренировке или соревновании. Создание календаря спортивных мероприятий тренером не требуется. Запись `activity_records` привязана к владельцу; дополнительные таблицы хранят упражнения, подходы, показатели и результат соревнования.

## Связь с функциями IDEF0 лабораторной №3

| Функция | Реализация |
| --- | --- |
| A1 — Профиль и измерения | `/profile`, `/measurements`, `athletes`, `athlete_measurements` |
| A2 — Ведение дневника | `/activities`, `activity_records` |
| A3 — Упражнения и результаты | `training_exercises`, `exercise_sets`, `training_metrics`, `competition_results` |
| A4 — Импорт внешних показателей | `/imports/csv`, `imports` |
| A5 — Аналитика | `/stats/overview`, `/stats/trends`, `/stats/recommendations` |

## Технические слои

```mermaid
flowchart LR
  A[React / Vite] -->|HTTP/JSON + Bearer JWT| B[FastAPI]
  B --> C[SQLAlchemy ORM]
  C --> D[(PostgreSQL 16)]
  E[CSV] --> B
  F[Caddy + HTTPS production] --> A
  F --> B
  G[Alembic] --> D
```

## Данные

`users -> athletes -> activity_records -> [training_exercises -> exercise_sets | training_metrics | competition_results | imports]`; личные измерения — `athlete_measurements`, справочники — `sport_types`, `exercise_catalog`, журнал аудита — `audit_events`.

`sql/schema.sql` генерируется из SQLAlchemy-моделей; Alembic `0001_initial` — неблокирующая базовая миграция. Важное ограничение: миграция вызывает `metadata.create_all(checkfirst=True)`, что полезно при переносе существующей БД v0.1, но **не исправляет автоматически несовпадающие старые колонки**. При будущих изменениях нужны явные Alembic `op.add_column`, `op.alter_column`, `op.create_index` и т.д.

## API и безопасность

- `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/me`, `DELETE /auth/account`.
- `/admin/users`, `/admin/audit` (только `admin`).
- `/activities` CRUD (строгая проверка владельца).
- `/imports/csv` (до 1 МБ; MIME и содержимое дополнительно проверяются форматом CSV).
- `/health`, `/sports`, `/exercises`, `/profile`, `/measurements`, `/stats/*`.

Роли тренера и полноценного администратора в интерфейсе пока не реализованы; доступ к административным маршрутам проверяется и документируется на уровне API. Все секреты конфигурируются через переменные окружения; реальные значения `.env` не хранятся в Git.
