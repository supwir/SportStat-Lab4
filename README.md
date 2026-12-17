# SportStat v0.5 — личный спортивный дневник и связь «спортсмен ↔ тренер»

Проект обновлён по методичке преподавателя «Обеспечение информационной безопасности»: PostgreSQL с ограниченной ролью, защита журнала аудита, серверная валидация, bcrypt, JWT, IDOR, защита cookie/CSRF, публичные документы 152-ФЗ, регистрация отдельного согласия с версией/временем/IP и cookie-баннер.

**Важно:** опубликование на реальном сайте требует юридического оформления, заполнения реальных реквизитов, возможно — уведомления Роскомнадзора, проверки локализации и HTTPS. Учебная реализация **не является подтверждением полного соответствия 152-ФЗ**. Не вводите настоящие медицинские данные до завершения этой проверки.


## Новое в v0.5: спортсмен и тренер

В приложении добавлено двустороннее подключение: тренер по желанию включает видимость в поиске, спортсмен отправляет запрос, тренер подтверждает, а спортсмен **отдельно** разрешает просмотр тренировок и/или соревнований. Оба разрешения исходно выключены. Тренер может оставлять рекомендации; спортсмен вправе отозвать доступ. Данные роста, веса и пульса тренеру **не передаются**. Описание интерфейса и API: [`docs/COACH_CONNECTIONS.md`](docs/COACH_CONNECTIONS.md).

### Обновление установленного v0.4.1 (Windows, без потери данных)

1. Распакуйте архив `SportStat_Lab4_v0.5_COACH_PATCH.zip` на рабочий стол, выполните `APPLY_COACH_V05.ps1` с параметром `-ProjectPath` для своей папки `SportStat-Lab4`. Перед перезаписью файлов создаётся резервная копия **вне репозитория**. `.env`, `docker-compose.yml`, `docker-compose.privacy.yml`, `docker-compose.security.yml`, `.git` и томы PostgreSQL не меняются.
2. В уже настроенной папке, где лежат все три Compose-файла, запустите:

   ```powershell
   cd "$HOME\Desktop\SportStat-Lab4"
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml up --build -d
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml ps
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml run --rm --no-deps migrate alembic current
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml exec backend pytest -q
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml exec backend python scripts/check_db_grants.py
   ```

3. Ожидается миграция **`0004_coach (head)`** и **28 пройденных тестов**. Для проверки связи потребуются два разных аккаунта — спортсмена и тренера.
4. Изменён текст согласия на обработку персональных данных (редакция `2026-12-17.3`). Ранее зарегистрированным пользователям нужно отдельно принять новую редакцию. Аккаунты, дневники и другие данные не стираются.
5. Никогда не выполняйте `docker compose down -v`, если хотите сохранить данные. Создайте резервную копию БД до обновления.

## Обновление установленного v0.3 на Windows без потери базы данных

1. Сделайте резервную копию БД. Для PostgreSQL в стандартном Docker-контейнере:

   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > /tmp/backup_v03.sql'
   docker cp sportstat-lab4-db-1:/tmp/backup_v03.sql "$HOME\Desktop\SportStat_before_security_v04.sql"
   ```

2. В папке проекта `SportStat-Lab4` должен быть применён архив `SportStat_Lab4_v0.4_SECURITY_PATCH.zip` с помощью `APPLY_V04.ps1`. Он **не перезаписывает** `.env`, `docker-compose.yml`, `.git` и не удаляет том PostgreSQL. Отдельный пароль `APP_DB_PASSWORD` генерируется и добавляется в `.env` автоматически, если его нет.
3. Запускать с **тремя compose-файлами** (последний переключает API на ограниченную роль):

   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml config --quiet
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml up --build -d --force-recreate
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml ps
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml run --rm --no-deps migrate alembic current
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml exec backend pytest -q
   docker compose -f docker-compose.yml -f docker-compose.privacy.yml -f docker-compose.security.yml exec backend python scripts/check_db_grants.py
   ```

   Миграции проверяются через **отдельный сервис `migrate`**, работающий под учётной записью владельца схемы. Команду `alembic current` нельзя выполнять в `backend`: этот контейнер намеренно использует роль `sportstat_runtime`, не имеющую доступа к `alembic_version`. Для обновления v0.5 должна быть ревизия `0004_coach`; операции изменения/удаления журнала для runtime-роли должны быть запрещены. Не выполняйте `docker compose down -v` — это уничтожит том с данными.
4. При локальном доступе через обычный `docker-compose.yml` проверьте порты из `docker compose ... ps`. На компьютере с двумя SportStat по-прежнему может использоваться `DB_HOST_PORT=5434`. **Не меняйте действующие порты без необходимости**.
5. Регистрационные согласия v0.3 потребуется подтвердить повторно, так как изменился текст документа (версия `2026-12-17.2`). Ранее введённые тренировки и аккаунты не удаляются.
6. Реквизиты из `.env` (`PD_OPERATOR_NAME`, `PD_OPERATOR_ADDRESS`, `PD_OPERATOR_EMAIL`, `PD_OPERATOR_GROUP`) указываются настоящие перед публикацией. Не добавляйте `.env` в Git.

## Как показать преподавателю

- `/privacy` — политика, `/consent` — отдельное согласие, `/terms` — отдельное соглашение, `/cookies` — объяснение cookies и изменение выбора.
- Регистрация без отметки на отдельное согласие блокируется; тренер не видит чужой дневник.
- `SELECT email,password_hash FROM users` (без демонстрации реальных email) — пароли не открытые.
- Проверка SQL-привилегий — `server/scripts/check_db_grants.py` и `sql/roles.sql`.
- 22 теста в локальной тестовой среде: для окончательной сдачи повторить в Docker с **реальным** пакетом bcrypt и PostgreSQL.
- Заполненные таблицы: `docs/ПР2_ИБ_ИНВЕНТАРИЗАЦИЯ.md`, `docs/SECURITY_MATRIX.md`, `docs/ПР2_ИБ_ПРОВЕРКА.md`.

## Известные ограничения

- Лимитер входов работает в памяти одного процесса; при нескольких репликах заменить на Redis.
- Cookies с Secure отправляются только по HTTPS в production. Локальный HTTP — демонстрационный режим, не публичный сервер.
- Аудит запрещено изменять runtime-пользователю в PostgreSQL, но администратор СУБД и владелец БД сохраняют привилегии. Не путать запрет роли с криптографически неизменяемым архивом.
- Refresh-токены обновляются и отзываются при выходе для **всей учётной записи**. Одноразовые refresh-токены и детектор повторного использования пока не реализованы.
- Данные в резервных копиях и обслуживание инцидентов требуют отдельного организационного регламента.

---

# SportStat — лабораторная работа № 4: программная реализация системы

SportStat — учебное веб-приложение для **личного учёта уже проведённых тренировок и результатов соревнований**. Спортсмен сам вводит упражнения, подходы, показатели и итоги стартов, затем смотрит дневник и графики прогресса. Организация турниров или запись на занятия в первую версию не входит.

**Отдельный репозиторий ЛР4 (после публикации):** https://github.com/supwir/SportStat-Lab4  
**Автор в ТЗ:** Кудрявцев Д. А.  
**Статус:** учебный прототип v0.2 (ЛР4); не предназначен для открытой публикации персональных данных без дополнительной проверки.

## Стек технологий

- **Клиент:** React, JavaScript, Vite, Recharts, Lucide.
- **Сервер:** Python 3.12+, FastAPI, Pydantic, PyJWT, bcrypt, Uvicorn.
- **Доступ к БД:** SQLAlchemy 2.0; миграции Alembic.
- **БД:** PostgreSQL 16; тесты используют отдельную SQLite-базу.
- **Контейнеризация:** Docker / Docker Compose.
- **Обратный прокси (шаблон деплоя):** Caddy, HTTPS при использовании настроенного домена.
- **Автоматические проверки:** pytest, GitHub Actions, сборка Vite.

Система из ТЗ также предусматривает Redis, импорт из Garmin/Strava/Apple Health, расширенные роли тренера/администратора, социальные функции. Они ещё не реализованы полностью. API-интеграции с фитнес-трекерами НЕ подменяются CSV-импортом.

## Требования

Docker Desktop с Docker Compose; Windows 10/11, Linux или macOS. Для запуска без Docker: Python 3.12+, Node.js 22, PostgreSQL 16.

## Быстрый старт (Windows / Docker)

```powershell
git clone https://github.com/supwir/SportStat-Lab4.git
cd SportStat-Lab4
Copy-Item .env.example .env
# Настроить .env, в частности JWT_SECRET и POSTGRES_PASSWORD
# Для локальной разработки в .env допустим SEED_DEMO=true.
docker compose up --build -d
docker compose ps
```

Сервисов три: `db`, `backend`, `frontend`. При старте backend выполняет `alembic upgrade head` (существующая база не удаляется), затем запускает FastAPI. PostgreSQL по умолчанию опубликован только на `127.0.0.1:5433`, поэтому не мешает другому локальному PostgreSQL на 5432.

Адреса после запуска:

| Сервис | Адрес |
| --- | --- |
| Сайт (React) | http://localhost:5173 |
| Swagger / OpenAPI | http://localhost:8000/docs |
| Проверка API | http://localhost:8000/health |

При `SEED_DEMO=true`: демо-аккаунт `demo@sportstat.example.com`, пароль `Demo12345!`. Он предназначен **исключительно для локального запуска**.

Остановить без потери данных: `docker compose down`. **Не выполнять** `docker compose down -v`, если нужно сохранить БД.

> Это самостоятельный репозиторий, не обновление существующего `supwir/SportStat`. Данные и Docker-том предыдущего проекта сюда автоматически не переносятся. Миграция 0001 создаёт схему БД в новой инсталляции.

## Структура репозитория

```text
SportStat-Lab4/
├── server/
│   ├── app/                 # API, SQLAlchemy модели, Pydantic, безопасность
│   ├── tests/               # pytest: сценарии и валидация
│   ├── migrations/versions/ # Alembic 0001_initial
│   ├── alembic.ini
│   └── Dockerfile
├── client/
│   ├── src/                 # React, страницы, маршруты, API-клиент
│   ├── public/samples/      # CSV-образцы
│   └── Dockerfile
├── sql/schema.sql           # PostgreSQL DDL (документация)
├── docker/                  # Caddy и Dockerfile для production web
├── docs/                    # ТЗ, схемы Draw.io, отчёт ЛР4, скриншоты
├── 01_create_repository.ps1 # публикация в отдельный репозиторий
├── 02_auto_commit.ps1      # необязательная автосинхронизация
├── .github/workflows/test.yml
├── docker-compose.yml      # разработка
├── docker-compose.prod.yml # шаблон деплоя
├── .env.example
└── .gitignore
```

## Реализованные функции

1. Регистрация, вход, access JWT (по умолчанию 60 минут), refresh JWT (7 дней), выход на клиенте.
2. Разграничение ролей: пользователь `athlete`, защищённые API `/admin/users` и `/admin/audit`; роль администратора нельзя получить через публичную регистрацию.
3. Личный профиль, журнал роста/веса/пульса, справочники видов спорта и упражнений.
4. CRUD личных тренировок и соревнований; упражнения, подходы, дистанция, время, пульс, место в соревновании.
5. Импорт CSV размером до 1 МБ, проверка формата и повторных загрузок.
6. Аналитика, графики и простые рекомендации без машинного обучения.
7. Серверная валидация Pydantic; стандартный ответ `{ "error": "...", "detail": ... }` и HTTP-статусы.
8. Журнал важных событий `audit_events` (входы, создание/изменение/удаление, импорт), проверка владения записью (IDOR).
9. Удаление аккаунта и связанных записей (`DELETE /auth/account` с паролем), ограниченный срок токенов.

**Ограничения:** пока нет пользовательского интерфейса администратора/тренера, механизмов отзыва refresh-токенов по одному устройству, полноценной регистрации согласий, Redis, социальных функций и реальных OAuth-интеграций трекеров. Refresh-токен можно обновить через API `/auth/refresh`, но интерфейс автоматически его пока не обновляет; после истечения access-токена требуется повторный вход.

## Переменные окружения

| Имя | Описание | Пример для локального запуска |
| --- | --- | --- |
| `POSTGRES_DB` | имя БД | `sportstat` |
| `POSTGRES_USER` | пользователь БД | `sportstat` |
| `POSTGRES_PASSWORD` | пароль БД | `dev_sportstat_change_me` |
| `DB_HOST_PORT` | внешний порт PostgreSQL | `5433` |
| `JWT_SECRET` | ключ подписи JWT | длинная случайная строка |
| `JWT_ACCESS_MINUTES` | срок access-токена | `60` |
| `JWT_REFRESH_DAYS` | срок refresh-токена | `7` |
| `APP_ENV` | `development` / `production` | `development` |
| `SEED_DEMO` | создавать демо-данные | `true` |
| `SITE_ADDRESS` | домен для Caddy | `example.org` |

Реальный файл `.env` исключён из Git. В production ключ JWT должен быть уникальным и не короче 32 символов, демо-режим выключен. Для пароля PostgreSQL, включающего `@`, `:` и прочие специальные символы, необходимо корректное URL-кодирование в `DATABASE_URL` (в compose используется строка подключения).

## Разработка без Docker и миграции

Сначала настройте PostgreSQL и переменную `DATABASE_URL`. Затем:

```powershell
cd server
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
$env:DATABASE_URL='postgresql+psycopg://sportstat:YOUR_PASSWORD@localhost:5433/sportstat'
$env:JWT_SECRET='YOUR_RANDOM_SECRET_AT_LEAST_32_CHARACTERS'
$env:SEED_DEMO='false'
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Во втором терминале:

```powershell
cd client
npm install
npm run dev
```

### Тесты

```powershell
cd server
pip install -r requirements-dev.txt
pytest -q
```

В dev-контейнере `INSTALL_TEST_DEPS=1` устанавливает pytest вместе с основными зависимостями, поэтому работает `docker compose exec backend pytest -q`. Тесты создают отдельный `test_sportstat.db` (SQLite); production и локальные данные PostgreSQL не затрагиваются. Проверяются токены, роли, CRUD, изоляция чужих записей, CSV, измерения, удаление аккаунта и ошибки валидации. Миграция проверяется: `alembic upgrade head` и `alembic current`. В GitHub Actions настроен запуск pytest и сборка клиента.

### Стиль работы с Git (GitFlow)

`main` — стабильная версия; `develop` — разработка; `feature/<название>` — одна задача. Коммит содержит логически законченное изменение, например `feat: add audit logging`. Локальный авто-коммитер из предыдущей версии **не обеспечивает GitFlow** — на время работы по ЛР4 его лучше остановить и делать смысловые коммиты вручную.

## Публичное развёртывание: шаблон, не выполнено

На VDS с Ubuntu: DNS-домен должен указывать на IP сервера, открыты порты 80/443, установлен Docker Compose, в `.env` настроены безопасные секреты, `APP_ENV=production`, `SEED_DEMO=false`, `SITE_ADDRESS=ВАШ_ДОМЕН`. Запуск:

```bash
docker compose -f docker-compose.prod.yml up --build -d
```

Caddy работает как HTTPS reverse proxy и отдаёт production-сборку React; `/api/*` перенаправляет к FastAPI. Backend и PostgreSQL не имеют открытых наружу портов. **Шаблон не означает, что деплой был проведён или домен проверен** — это отдельный пункт на сервере.

## Безопасность и ограничения

Используются ORM вместо ручной конкатенации SQL, проверка владельца каждой записи, bcrypt-хеши паролей, JWT с ограниченным сроком действия, серверная валидация, ограничение загрузки до 1 МБ, CORS и аудит событий. CSRF-токены не используются, поскольку аутентификация в текущем API основана на Bearer-токенах, передаваемых в `Authorization`, а не на cookie. Хранение JWT в `localStorage` подходит для учебного MVP, но требует усиления защиты от XSS перед публичным развёртыванием.

## Документы ЛР4

- `docs/ОТЧЕТ_ЛР4_SportStat.docx` — отчёт по образцу принятой работы с результатами проверок.
- `docs/ОТЧЕТ_ЛР4_SportStat.pdf` — версия для просмотра.
- `docs/screenshots/README.txt` — какие снимки работающего приложения получить на своём ПК.

В отчёте отдельно помечены непроверенные действия (полный Docker-запуск после обновления и внешний деплой). Перед защитой дополните его реальными скриншотами с вашего компьютера.


## Отдельный репозиторий GitHub для лабораторной №4

Это независимая копия SportStat, предназначенная для сдачи ЛР4. Исходный репозиторий `supwir/SportStat` не изменяется.

В PowerShell из папки `SportStat-Lab4` (Git для Windows и GitHub CLI должны быть установлены):

```powershell
# Если GitHub CLI ещё не установлен:
winget install --id GitHub.cli -e
# Откройте новое окно PowerShell после установки.
gh auth login --hostname github.com --web
# Убедитесь, что активный пользователь GitHub — supwir.
gh api user --jq '.login'
powershell -NoProfile -ExecutionPolicy Bypass -File .\01_create_repository.ps1
```

Скрипт создаёт приватный репозиторий `supwir/SportStat-Lab4` (если он отсутствует), делает первичный коммит и выполняет push в main. Он **не** переименовывает и не перепривязывает `supwir/SportStat`.

Для необязательной локальной автосинхронизации: `powershell -NoProfile -ExecutionPolicy Bypass -File .\02_auto_commit.ps1`. Она работает только пока открыт соответствующий PowerShell. Если требуется строгая модель GitFlow из методички, лучше коммитить логически завершённые задачи вручную.
