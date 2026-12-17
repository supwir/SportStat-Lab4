# Матрица информационной безопасности SportStat v0.5 — Практическая работа №2

| Уровень | Угроза | Мера | Реализация |
| --- | --- | --- | --- |
| СУБД | Утечка паролей | Хеширование bcrypt | `server/app/security.py`, `users.password_hash` |
| СУБД | Эскалация привилегий | Непривилегированная роль `sportstat_runtime`, GRANT/REVOKE | `sql/roles.sql`, `server/scripts/setup_roles.py`, `docker-compose.security.yml` |
| СУБД | Подмена/удаление журнала | Only SELECT+INSERT для runtime, запрещены UPDATE/DELETE/TRUNCATE | `audit_events`, `server/scripts/check_db_grants.py` |
| СУБД | Повреждение связей/ролей | PK, FK, UNIQUE, CHECK | `server/app/models.py`, `server/migrations/versions/0003_security_sessions.py` |
| Сервер | SQL-инъекции | ORM с привязкой параметров | `server/app/main.py` |
| Сервер | IDOR | Проверка `athlete_id` и серверных ролей | `main.py::find_activity`, `security.py::require_admin` |
| Сервер | Подделка данных | Pydantic validation, CSV limits | `schemas.py`, `main.py` |
| Сервер | Подбор пароля | HTTP 429 после 5 ошибок в течение 15 минут (один процесс) | `web_security.py`; для нескольких реплик нужен Redis |
| Сервер | Перехват/повторное использование токена | JWT exp, HttpOnly refresh cookie, `token_version` при logout | `security.py`, `web_security.py`, `main.py` |
| Сервер | Утечка секретов | `.env` вне Git, отдельный пароль БД приложения | `.gitignore`, `.env.example` |
| Сервер | Недостаток аудита | Входы, неудачные попытки, операции, IP и время | `main.py::audit`, `audit_events` |
| Клиент | XSS | Стандартное React экранирование; без HTML-инъекций | `client/src/App.jsx`, `LegalAndCookies.jsx` |
| Клиент | CSRF | SameSite=Lax, проверяемый CSRF header для cookie refresh/logout | `client/src/api.js`, `server/app/web_security.py` |
| Клиент | Кража access JWT из localStorage | Только JS-память, восстановление из HttpOnly refresh | `client/src/api.js` |
| РКН | Отсутствие политики | Отдельная публичная страница/ссылка | `/privacy`, `privacy.py`, `LegalAndCookies.jsx` |
| РКН | Скрытое/предустановленное согласие | Отдельный документ, неотмеченный чекбокс, блокировка, IP+версия+время | `/consent`, `/auth/register`, `user_consents` |
| РКН | Смешение соглашения с согласием | Отдельная страница условий | `/terms` |
| РКН | Cookies без выбора | Баннер, отказ от необязательных, нет трекеров | `CookieBanner` |
| РКН | Отсутствие реквизитов | Параметры оператора через `.env`; заполнить перед публикацией | `/privacy`, `PD_OPERATOR_*` |
| РКН | Нет права на удаление | `DELETE /auth/account`; отзыв физиологии | `main.py`, `AccountDeletePanel` |
| РКН | Нет HTTPS и локализации | Шаблон Caddy, подготовка сервера/провайдера | `docker-compose.prod.yml`, развёртывание не подтверждено |
| РКН | Неуведомление регулятора | Организационный шаг через портал РКН | Не выполнен, не может быть заменён кодом |

| СУБД | Подмена истории разрешений спортсмена | Append-only роли приложения: только SELECT/INSERT | `coach_permission_events`, `sql/roles.sql`, `check_db_grants.py` |
| Сервер | Тренер читает чужой дневник (IDOR) | Для каждого чтения требуются подтверждённая связь, актуальное согласие и явно разрешённый тип записей | `coach_api.py::permitted_link`, `coach_visible_records` |
| Сервер | Неявное предоставление доступа при принятии запроса | `share_trainings=false`, `share_competitions=false` до отдельного решения спортсмена | `coach_links`, `coach_api.py::respond`, `set_permissions` |
| Сервер | Просмотр медицинских измерений тренером | Явная проекция без `athlete_measurements`, `avg_hr_bpm`; отдельные IDOR-тесты | `coach_api.py::safe_activity`, `test_coach_connections.py` |
| Клиент | Принудительный поиск тренера | Видимость только по opt-in, email не публикуется | `users.coach_discoverable`, `CoachConnections.jsx` |
| ПДн | Невозможность отозвать разрешение | Немедленный отзыв, флаги сбрасываются, журнал сохраняет действие | `coach_api.py::revoke_coach`, `coach_permission_events` |

См. `ПР2_ИБ_ИНВЕНТАРИЗАЦИЯ.md` и `ПР2_ИБ_ПРОВЕРКА.md`.
