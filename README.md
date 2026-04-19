# ПММ — Платформа для митапов с QR-учётом участников и мерч-магазином

---

## Содержание

- [Обзор системы](#обзор-системы)
- [Технологический стек](#технологический-стек)
- [Архитектура](#архитектура)
- [Быстрый старт](#быстрый-старт)
- [Конфигурация](#конфигурация)
- [API Reference](#api-reference)
  - [Авторизация](#авторизация-apiv1auth)
  - [События](#события-apiv1events)
  - [Регистрации и QR](#регистрации-и-qr)
  - [Мерч и заказы](#мерч-и-заказы)
- [Документация разработчика](#документация-разработчика)
  - [Структура проекта](#структура-проекта)
  - [Модуль auth](#модуль-auth)
  - [Модуль events](#модуль-events)
  - [Модуль registrations](#модуль-registrations)
  - [Модуль merch](#модуль-merch)
  - [Интеграции](#интеграции)
  - [Поток запроса](#поток-запроса)
- [Документация пользователя](#документация-пользователя)
  - [Участник](#роль-участник)
  - [Организатор](#роль-организатор)
- [Тестирование](#тестирование)
- [Развёртывание](#развёртывание)

---

## Обзор системы

ПММ — веб-платформа, автоматизирующая полный цикл митапов:

| Функция | Описание |
|---|---|
| Каталог событий | Просмотр и фильтрация митапов по городу, теме, дате |
| QR-регистрация | Уникальный HMAC-подписанный QR-билет для каждого участника |
| Сканирование | Организатор сканирует QR → автоматическое начисление баллов |
| Мерч-магазин | Покупка товаров за внутренние баллы |
| Email-уведомления | QR-билет на email, подтверждение заказа |

---

## Технологический стек

| Слой | Технология |
|---|---|
| Язык | Python 3.12 |
| Фреймворк | FastAPI 0.115 (async/await, OpenAPI) |
| ORM | SQLAlchemy 2.0 (async) |
| База данных | PostgreSQL 15 |
| Кэш | Redis 7 |
| Медиа | MinIO S3-совместимое хранилище |
| Аутентификация | JWT (python-jose) + bcrypt (passlib) |
| QR-генерация | segno (HMAC-подписанные токены) |
| Email | aiosmtplib / SendGrid |
| Контейнеризация | Docker + Docker Compose |
| Тесты | pytest + pytest-asyncio + httpx |

---

## Архитектура

Система построена по паттерну **MVC + Service Layer** в рамках трёхуровневой архитектуры.

```
HTTP-запрос
    │
    ▼
[Nginx] — TLS termination, rate-limit, static files
    │
    ▼
[FastAPI Middleware] — CORS, логирование, обработка исключений
    │
    ▼
[Router / Controller] — маршрутизация, JWT-аутентификация (Depends),
                        валидация входных данных (Pydantic)
    │
    ▼
[Service] — бизнес-логика: проверки, расчёты, оркестрация
    │              │                │
    ▼              ▼                ▼
[Model/ORM]   [Redis]          [Integrations]
(PostgreSQL)  (кэш/rate)       (S3, Email, segno QR)
    │
    ▼
[Pydantic Schema / View] — сериализация ответа (response_model)
    │
    ▼
HTTP-ответ (JSON)
```

### Слои MVC

| Слой | Файл | Роль |
|---|---|---|
| **Model** | `models.py` | SQLAlchemy ORM — описание таблиц БД |
| **View** | `schemas.py` | Pydantic — схемы запросов и ответов |
| **Controller** | `router.py` | FastAPI `APIRouter` — маршрутизация HTTP |
| **Service** | `service.py` | Бизнес-логика, независимая от HTTP |

---

## Быстрый старт

### Требования

- Docker >= 24
- Docker Compose >= 2.20

### Запуск

```bash
# 1. Клонировать репозиторий
git clone <repo-url>
cd backend

# 2. Создать файл окружения
cp .env.example .env
# Отредактировать .env при необходимости

# 3. Поднять все сервисы
docker compose up -d

# 4. Применить миграции БД
docker compose exec backend alembic upgrade head
```

После запуска доступны:

| Сервис | URL |
|---|---|
| API (Swagger UI) | http://localhost:8000/docs |
| API (ReDoc) | http://localhost:8000/redoc |
| Health check | http://localhost:8000/health |
| MinIO Console | http://localhost:9001 |

---

## Конфигурация

Все параметры задаются через `.env` (см. `.env.example`):

```dotenv
# База данных
DATABASE_URL=postgresql+asyncpg://pmm:pmmsecret@postgres:5432/pmm

# Redis
REDIS_URL=redis://redis:6379/0

# MinIO / S3
MINIO_ENDPOINT=minio:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET=merch
MINIO_USE_SSL=false

# JWT
JWT_SECRET=change-me-in-production   # ОБЯЗАТЕЛЬНО сменить в prod
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60

# Email (SMTP)
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=noreply@example.com
SMTP_PASSWORD=smtp-password
SMTP_FROM=noreply@example.com

# Приложение
APP_ENV=development
FRONTEND_URL=http://localhost:3000
POINTS_PER_VISIT=10
```

---

## API Reference

Базовый префикс всех эндпоинтов: `/api/v1`

Аутентификация: заголовок `Authorization: Bearer <token>`

### Авторизация `/api/v1/auth`

#### `POST /auth/register` — Регистрация пользователя

**Тело запроса:**
```json
{
  "name": "Алексей Щербачев",
  "email": "alex@example.com",
  "password": "secret123"
}
```

**Ответ `201`:**
```json
{
  "id": 1,
  "name": "Алексей Щербачев",
  "email": "alex@example.com",
  "role": "participant",
  "points": 0,
  "created_at": "2026-04-19T12:00:00Z"
}
```

| Код | Описание |
|---|---|
| 201 | Пользователь создан |
| 409 | Email уже зарегистрирован |

---

#### `POST /auth/login` — Авторизация

**Тело запроса:**
```json
{
  "email": "alex@example.com",
  "password": "secret123"
}
```

**Ответ `200`:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

| Код | Описание |
|---|---|
| 200 | Токен выдан |
| 401 | Неверный email или пароль |

---

#### `GET /auth/me` — Текущий пользователь

> Требует: `Authorization: Bearer <token>`

**Ответ `200`:** объект `UserRead` (см. регистрацию).

---

#### `POST /auth/organizer-profile` — Создать профиль организатора

> Требует авторизации.

**Тело запроса:**
```json
{
  "display_name": "Команда МИРЭА Dev",
  "organization": "РТУ МИРЭА"
}
```

**Ответ `201`:** объект `OrganizerRead`. Роль пользователя меняется на `organizer`.

---

### События `/api/v1/events`

#### `GET /events` — Список событий

**Query-параметры:**

| Параметр | Тип | Описание |
|---|---|---|
| `city` | string | Фильтр по городу |
| `topic` | string | Фильтр по теме |
| `date_from` | datetime | Начало диапазона дат |
| `date_to` | datetime | Конец диапазона дат |

По умолчанию возвращаются только опубликованные события (`status=published`).

**Ответ `200`:**
```json
[
  {
    "id": 1,
    "organizer_id": 1,
    "title": "PyCon Russia 2026",
    "description": "Конференция Python-разработчиков",
    "date": "2026-06-01T10:00:00+03:00",
    "location": "Москва, Технопарк",
    "city": "Москва",
    "topic": "Python",
    "capacity": 200,
    "status": "published",
    "created_at": "2026-04-01T00:00:00Z",
    "registered_count": 47
  }
]
```

---

#### `GET /events/{event_id}` — Событие по ID

**Ответ `200`:** объект `EventRead`.  
**Ответ `404`:** событие не найдено.

---

#### `POST /events` — Создать событие

> Требует роли `organizer` или `admin`.

**Тело запроса:**
```json
{
  "title": "PyCon Russia 2026",
  "description": "Конференция Python-разработчиков",
  "date": "2026-06-01T10:00:00+03:00",
  "location": "Москва, Технопарк",
  "city": "Москва",
  "topic": "Python",
  "capacity": 200
}
```

**Ответ `201`:** объект `EventRead`.

---

#### `PUT /events/{event_id}` — Обновить событие

> Требует роли `organizer`. Можно изменить только своё событие до его начала.

**Тело запроса** — любые поля из `EventCreate` (все опциональны), плюс `status`.

---

#### `DELETE /events/{event_id}` — Удалить событие

> Требует роли `organizer`. Удаляет событие и все связанные регистрации.

**Ответ `204`:** нет содержимого.

---

### Регистрации и QR

#### `POST /events/{event_id}/register` — Зарегистрироваться на событие

> Требует авторизации (роль `participant`).

**Ответ `201`:**
```json
{
  "id": 5,
  "user_id": 1,
  "event_id": 1,
  "qr_code": "1:1:a3f9c2d1...:8b4e...",
  "status": "active",
  "created_at": "2026-04-19T14:00:00Z"
}
```

| Код | Описание |
|---|---|
| 201 | Регистрация создана, QR сгенерирован |
| 404 | Событие не найдено |
| 409 | Уже зарегистрирован или мест нет |
| 400 | Событие не опубликовано |

---

#### `GET /registrations/my` — Мои регистрации

> Требует авторизации.

**Ответ `200`:** список объектов `RegistrationRead`.

---

#### `GET /registrations/{registration_id}/qr` — QR-код в PNG

> Требует авторизации. Возвращает изображение.

**Ответ `200`:** `Content-Type: image/png` — QR-код для показа на входе.

---

#### `DELETE /registrations/{registration_id}` — Отменить регистрацию

> Требует авторизации. Отмена возможна **не позднее чем за 2 часа** до события.

**Ответ `204`:** нет содержимого.

| Код | Описание |
|---|---|
| 204 | Отменено успешно |
| 400 | Отмена невозможна (менее 2 ч до события) |
| 404 | Регистрация не найдена |

---

#### `POST /registrations/scan` — Сканировать QR

> Требует роли `organizer`. Отмечает посещение и начисляет баллы.

**Тело запроса:**
```json
{
  "qr_code": "1:1:a3f9c2d1...:8b4e..."
}
```

**Ответ `200`:**
```json
{
  "registration_id": 5,
  "user_id": 1,
  "event_id": 1,
  "points_awarded": 10
}
```

| Код | Описание |
|---|---|
| 200 | QR принят, посещение записано, баллы начислены |
| 400 | Невалидный QR-код |
| 403 | Событие принадлежит другому организатору |
| 404 | Активная регистрация не найдена |

---

### Мерч и заказы

#### `GET /merch` — Каталог мерча

**Query-параметры:**

| Параметр | Тип | Описание |
|---|---|---|
| `category` | string | Фильтр по категории (`clothing`, `accessories`, …) |

**Ответ `200`:**
```json
[
  {
    "id": 1,
    "name": "Футболка ПММ",
    "description": "Хлопок 100%, логотип платформы",
    "price": "500.00",
    "stock": 98,
    "image_url": "http://minio:9000/merch/merch/1",
    "category": "clothing",
    "is_active": true
  }
]
```

---

#### `GET /merch/{item_id}` — Товар по ID

**Ответ `200`:** объект `MerchItemRead`.  
**Ответ `404`:** товар не найден.

---

#### `POST /merch` — Добавить товар

> Требует роли `organizer` или `admin`.

**Тело запроса:**
```json
{
  "name": "Футболка ПММ",
  "description": "Хлопок 100%",
  "price": "500.00",
  "stock": 100,
  "category": "clothing"
}
```

---

#### `PUT /merch/{item_id}` — Обновить товар

> Требует роли `organizer` / `admin`. Все поля опциональны.

---

#### `DELETE /merch/{item_id}` — Снять товар с продажи

> Мягкое удаление: `is_active = false`. Требует роли `organizer` / `admin`.

---

#### `POST /merch/{item_id}/image` — Загрузить фото товара

> Требует роли `organizer` / `admin`. Тело: `multipart/form-data`, поле `file`.

Фото сохраняется в MinIO S3, `image_url` обновляется.

---

#### `POST /orders` — Оформить заказ

> Требует авторизации. Оплата — внутренние баллы пользователя.

**Тело запроса:**
```json
{
  "items": [
    { "merch_item_id": 1, "quantity": 2 },
    { "merch_item_id": 3, "quantity": 1 }
  ]
}
```

**Ответ `201`:**
```json
{
  "id": 10,
  "user_id": 1,
  "total_price": "1500.00",
  "status": "pending",
  "created_at": "2026-04-19T15:00:00Z",
  "items": [
    { "id": 20, "merch_item_id": 1, "quantity": 2, "price": "500.00" },
    { "id": 21, "merch_item_id": 3, "quantity": 1, "price": "500.00" }
  ]
}
```

| Код | Описание |
|---|---|
| 201 | Заказ создан, баллы списаны |
| 402 | Недостаточно баллов |
| 409 | Нет нужного количества товара на складе |

---

#### `GET /orders/my` — Мои заказы

**Ответ `200`:** список объектов `OrderRead`.

---

#### `GET /orders/{order_id}` — Заказ по ID

**Ответ `200`:** объект `OrderRead`.  
**Ответ `404`:** заказ не найден или принадлежит другому пользователю.

---

## Документация разработчика

### Структура проекта

```
backend/
├── app/
│   ├── main.py                  # Точка входа: FastAPI app, CORS, роутеры
│   ├── core/
│   │   ├── config.py            # Pydantic BaseSettings — все env-переменные
│   │   ├── security.py          # JWT (создание/декод), bcrypt (хеш/верификация)
│   │   └── dependencies.py      # Depends: get_current_user, require_role
│   ├── db/
│   │   ├── base.py              # DeclarativeBase для SQLAlchemy
│   │   └── session.py           # Async engine, sessionmaker, get_db
│   ├── modules/
│   │   ├── auth/                # Пользователи и авторизация
│   │   │   ├── models.py        # User, Organizer (ORM)
│   │   │   ├── schemas.py       # UserCreate/Read, TokenResponse, OrganizerCreate/Read
│   │   │   ├── service.py       # AuthService: register, login, organizer profile
│   │   │   └── router.py        # /auth/register, /auth/login, /auth/me
│   │   ├── events/              # Митапы
│   │   │   ├── models.py        # Event (ORM)
│   │   │   ├── schemas.py       # EventCreate/Update/Read/Filter
│   │   │   ├── service.py       # EventService: CRUD + Redis-кэш
│   │   │   └── router.py        # GET/POST/PUT/DELETE /events
│   │   ├── registrations/       # Регистрации и QR
│   │   │   ├── models.py        # Registration (ORM)
│   │   │   ├── schemas.py       # RegistrationRead, ScanRequest, ScanResult
│   │   │   ├── service.py       # RegistrationService: register, cancel, scan
│   │   │   └── router.py        # /events/{id}/register, /registrations/…
│   │   └── merch/               # Мерч-магазин
│   │       ├── models.py        # MerchItem, Order, OrderItem (ORM)
│   │       ├── schemas.py       # MerchItemCreate/Read, OrderCreate/Read
│   │       ├── service.py       # MerchService: каталог + заказы + S3
│   │       └── router.py        # /merch, /orders
│   ├── integrations/
│   │   ├── redis.py             # Singleton Redis-клиент
│   │   ├── s3.py                # S3Client (MinIO/AWS): upload → URL
│   │   └── email.py             # SMTP: QR-билет, подтверждения, статусы заказов
│   └── tests/
│       ├── conftest.py          # Фикстуры: SQLite in-memory, AsyncClient
│       ├── test_auth.py
│       ├── test_events.py
│       ├── test_registrations.py
│       └── test_merch.py
├── alembic/                     # Миграции БД
│   ├── env.py                   # Async Alembic + автоимпорт моделей
│   └── versions/                # Файлы миграций
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── pytest.ini
└── .env.example
```

---

### Модуль auth

#### `app.core.security`

```python
def hash_password(plain: str) -> str:
    """
    Хеширует пароль алгоритмом bcrypt.

    :param plain: Пароль в открытом виде.
    :returns: Bcrypt-хеш пароля для хранения в БД.
    """

def verify_password(plain: str, hashed: str) -> bool:
    """
    Проверяет соответствие пароля его хешу.

    :param plain: Пароль в открытом виде.
    :param hashed: Хеш из БД.
    :returns: True если пароль совпадает, False иначе.
    """

def create_access_token(subject: Any, extra: dict | None = None) -> str:
    """
    Создаёт JWT access-токен.

    :param subject: Идентификатор субъекта (user_id).
    :param extra: Дополнительные поля payload (например, role).
    :returns: Подписанный JWT-токен.
    :raises: Нет — ошибки конфигурации проявляются при декодировании.
    """

def decode_token(token: str) -> dict:
    """
    Декодирует и верифицирует JWT-токен.

    :param token: Bearer-токен из заголовка Authorization.
    :returns: Payload словарь, или пустой dict при невалидном токене.
    """
```

#### `app.modules.auth.service.AuthService`

```python
class AuthService:
    """
    Сервис аутентификации и управления пользователями.

    Attributes:
        db (AsyncSession): Сессия базы данных.
    """

    async def register(self, data: UserCreate) -> User:
        """
        Регистрирует нового пользователя.

        :param data: Данные регистрации (name, email, password).
        :returns: Созданный объект User.
        :raises HTTPException 409: Если email уже занят.
        """

    async def login(self, email: str, password: str) -> str:
        """
        Аутентифицирует пользователя и выдаёт JWT-токен.

        :param email: Email пользователя.
        :param password: Пароль в открытом виде.
        :returns: JWT access-токен.
        :raises HTTPException 401: Если учётные данные неверны.
        """

    async def create_organizer_profile(
        self, user: User, data: OrganizerCreate
    ) -> Organizer:
        """
        Создаёт профиль организатора и повышает роль пользователя.

        :param user: Текущий авторизованный пользователь.
        :param data: Данные профиля (display_name, organization).
        :returns: Созданный объект Organizer.
        :raises HTTPException 409: Если профиль уже существует.
        """
```

---

### Модуль events

#### `app.modules.events.service.EventService`

```python
class EventService:
    """
    Сервис управления событиями с Redis-кэшированием.

    Attributes:
        db (AsyncSession): Сессия базы данных.
        redis (Redis | None): Клиент Redis. При None кэш отключён.
        CACHE_TTL (int): Время жизни кэша списка событий (60 сек).
    """

    async def create(self, organizer_id: int, data: EventCreate) -> Event:
        """
        Создаёт новое событие и инвалидирует кэш.

        :param organizer_id: ID организатора-создателя.
        :param data: Данные события.
        :returns: Созданный объект Event.
        """

    async def list_events(self, filters: EventFilter) -> list[EventRead]:
        """
        Возвращает список событий с фильтрацией.

        Результат кэшируется в Redis по ключу events:list:{filters_json}.
        При наличии кэша — чтение из Redis, иначе запрос к БД.

        :param filters: Параметры фильтрации (city, topic, date_from, date_to, status).
        :returns: Список EventRead с полем registered_count.
        """

    async def update(
        self, event_id: int, organizer_id: int, data: EventUpdate
    ) -> Event:
        """
        Обновляет событие. Разрешено только владельцу до начала события.

        :param event_id: ID события.
        :param organizer_id: ID организатора (проверка владения).
        :param data: Поля для обновления (все опциональны).
        :returns: Обновлённый объект Event.
        :raises HTTPException 403: Если событие чужое.
        :raises HTTPException 400: Если событие уже началось.
        """

    async def delete(self, event_id: int, organizer_id: int) -> None:
        """
        Удаляет событие и все связанные регистрации (cascade).

        :param event_id: ID события.
        :param organizer_id: ID организатора (проверка владения).
        :raises HTTPException 403: Если событие чужое.
        """
```

---

### Модуль registrations

#### QR-токен

```python
def _generate_qr_token(user_id: int, event_id: int) -> str:
    """
    Генерирует уникальный HMAC-SHA256 подписанный токен для QR-кода.

    Формат токена: ``{user_id}:{event_id}:{nonce}:{hmac_signature}``

    Каждый токен уникален благодаря случайному nonce (uuid4).
    Подпись предотвращает подделку QR-кодов.

    :param user_id: ID пользователя.
    :param event_id: ID события.
    :returns: Подписанная строка токена.
    """

def _verify_qr_token(token: str) -> tuple[int, int] | None:
    """
    Верифицирует HMAC-подпись QR-токена.

    :param token: Строка токена из QR-кода.
    :returns: Кортеж (user_id, event_id) при корректной подписи,
              None если токен невалиден или подпись не совпадает.
    """

def generate_qr_image_bytes(token: str) -> bytes:
    """
    Генерирует QR-код в формате PNG.

    Использует библиотеку segno с уровнем коррекции ошибок H (30%).
    Масштаб: 8x (высокое разрешение для печати).

    :param token: Строка данных для кодирования в QR.
    :returns: PNG-изображение в виде байтовой строки.
    """
```

#### `app.modules.registrations.service.RegistrationService`

```python
class RegistrationService:
    """
    Сервис регистрации участников на события и QR-сканирования.

    Attributes:
        db (AsyncSession): Сессия базы данных.
    """

    async def register(self, user_id: int, event_id: int) -> Registration:
        """
        Регистрирует пользователя на событие и генерирует QR-токен.

        Выполняет проверки:
        - Событие существует и опубликовано
        - Пользователь ещё не зарегистрирован
        - Есть свободные места (registered < capacity)

        :param user_id: ID участника.
        :param event_id: ID события.
        :returns: Созданная регистрация с QR-токеном.
        :raises HTTPException 404: Событие не найдено.
        :raises HTTPException 400: Событие не опубликовано.
        :raises HTTPException 409: Дублирующаяся регистрация или нет мест.
        """

    async def cancel(self, registration_id: int, user_id: int) -> None:
        """
        Отменяет регистрацию участника.

        Отмена запрещена менее чем за 2 часа до начала события.

        :param registration_id: ID регистрации.
        :param user_id: ID пользователя (для проверки владения).
        :raises HTTPException 400: Менее 2 ч до события.
        :raises HTTPException 404: Регистрация не найдена.
        """

    async def scan(self, qr_code: str, organizer_user_id: int) -> ScanResult:
        """
        Обрабатывает сканирование QR-кода организатором.

        Последовательность действий:
        1. Верификация HMAC-подписи токена
        2. Проверка, что событие принадлежит данному организатору
        3. Поиск активной регистрации
        4. Статус регистрации → attended
        5. Начисление баллов пользователю (user.points += POINTS_PER_VISIT)

        :param qr_code: Строка QR-кода от сканера.
        :param organizer_user_id: ID пользователя-организатора.
        :returns: Результат сканирования с количеством начисленных баллов.
        :raises HTTPException 400: Невалидный QR.
        :raises HTTPException 403: Событие чужого организатора.
        :raises HTTPException 404: Активная регистрация не найдена.
        """
```

---

### Модуль merch

#### `app.modules.merch.service.MerchService`

```python
class MerchService:
    """
    Сервис каталога мерча и оформления заказов.

    Attributes:
        db (AsyncSession): Сессия базы данных.
        redis (Redis | None): Клиент Redis для кэша каталога.
        s3 (S3Client | None): Клиент S3 для загрузки фото.
        CACHE_TTL (int): Время жизни кэша каталога (120 сек).
    """

    async def create_order(self, user_id: int, data: OrderCreate) -> Order:
        """
        Оформляет заказ мерча за внутренние баллы пользователя.

        Транзакция включает:
        1. Проверку наличия каждого товара (stock >= quantity)
        2. Расчёт итоговой суммы
        3. Проверку баланса баллов (user.points >= total)
        4. Списание баллов
        5. Уменьшение остатков на складе
        6. Создание Order и OrderItem записей

        :param user_id: ID покупателя.
        :param data: Список позиций заказа (merch_item_id, quantity).
        :returns: Созданный объект Order со связанными OrderItem.
        :raises HTTPException 402: Недостаточно баллов.
        :raises HTTPException 409: Нет нужного количества товара.
        """
```

---

### Интеграции

#### `app.integrations.redis`

```python
async def get_redis() -> Redis | None:
    """
    Возвращает singleton-экземпляр Redis-клиента.

    При недоступности Redis возвращает None — приложение продолжает
    работать без кэша (graceful degradation).

    :returns: Подключённый Redis-клиент или None.
    """
```

#### `app.integrations.s3.S3Client`

```python
class S3Client:
    """
    Клиент для работы с S3-совместимым хранилищем (MinIO / AWS S3).

    Автоматически создаёт bucket при первом подключении.
    """

    async def upload(self, key: str, data: bytes, content_type: str) -> str:
        """
        Загружает файл в S3 и возвращает публичный URL.

        :param key: Ключ объекта в bucket (например, 'merch/42').
        :param data: Содержимое файла в байтах.
        :param content_type: MIME-тип ('image/jpeg', 'image/png' и т.д.).
        :returns: Публичный URL загруженного файла.
        """
```

#### `app.integrations.email`

```python
async def send_qr_ticket(
    to_email: str, user_name: str, event_title: str, qr_png: bytes
) -> None:
    """
    Отправляет QR-билет пользователю на email.

    :param to_email: Email получателя.
    :param user_name: Имя пользователя для персонализации.
    :param event_title: Название события.
    :param qr_png: QR-код в формате PNG (bytes).
    """

async def send_order_status(
    to_email: str, user_name: str, order_id: int, status: str
) -> None:
    """
    Уведомляет пользователя об изменении статуса заказа.

    :param to_email: Email получателя.
    :param user_name: Имя пользователя.
    :param order_id: Номер заказа.
    :param status: Новый статус ('paid', 'shipped', 'completed').
    """
```

---

### Поток запроса

Пример: участник регистрируется на событие (`POST /api/v1/events/1/register`)

```
1. Nginx        — принимает HTTPS, проксирует на :8000
2. Middleware   — CORS, логирование
3. Router       — POST /events/{event_id}/register
4. Depends      — get_current_user: декодирует JWT → находит User в БД
5. Service      — RegistrationService.register(user.id, event_id):
                   a. Получает Event из БД → проверяет status=published
                   b. Проверяет дублирующуюся регистрацию
                   c. Проверяет capacity (SELECT COUNT WHERE status=active)
                   d. _generate_qr_token(user_id, event_id) → HMAC-токен
                   e. INSERT INTO registrations …
6. Integration  — (опц.) email.send_qr_ticket(user.email, …, qr_png)
7. Schema       — RegistrationRead.model_validate(registration)
8. Response     — HTTP 201 + JSON
```

---

## Документация пользователя

### Роль: Участник

#### Регистрация и вход

1. Перейдите на главную страницу платформы
2. Нажмите **«Зарегистрироваться»**
3. Заполните форму: имя, email, пароль
4. На указанный email придёт письмо с подтверждением
5. После подтверждения войдите через **«Войти»**

#### Просмотр митапов

- На главной странице отображается лента ближайших митапов
- Используйте фильтры: **Город**, **Тема**, **Дата** — для поиска нужного события
- Нажмите на карточку события, чтобы увидеть подробное описание

#### Регистрация на митап

1. Откройте страницу события
2. Нажмите кнопку **«Зарегистрироваться»**
3. Система мгновенно сгенерирует уникальный QR-билет
4. QR-код отобразится в вашем **Личном кабинете → Мои билеты**
5. Копия QR-билета будет отправлена на ваш email

> **Важно:** отменить регистрацию можно **не позднее чем за 2 часа** до начала события.

#### На мероприятии

1. Откройте QR-билет в личном кабинете или в письме
2. Покажите QR-код организатору для сканирования
3. После успешного сканирования на ваш счёт автоматически начислятся **баллы** (10 баллов за каждое посещение)

#### Мерч-магазин

1. Перейдите в раздел **«Мерч»**
2. Просмотрите каталог — футболки, кружки, стикеры и другие товары
3. Используйте фильтры по категориям
4. Нажмите **«Купить»** и выберите количество
5. Оплата производится внутренними **баллами** (без реальных денег)
6. Подтверждение заказа придёт на email

#### Баллы

| Действие | Баллы |
|---|---|
| Посещение митапа (QR отсканирован) | +10 |
| Покупка товара (цена в баллах) | −N |

Текущий баланс баллов отображается в шапке личного кабинета.

---

### Роль: Организатор

#### Получение роли организатора

1. Зарегистрируйтесь как обычный пользователь
2. В личном кабинете перейдите в **«Настройки → Стать организатором»**
3. Заполните: отображаемое имя и название организации
4. После сохранения в вашем аккаунте появится панель организатора

#### Создание события

1. В панели организатора нажмите **«Создать событие»**
2. Заполните форму:

| Поле | Обязательно | Описание |
|---|---|---|
| Название | Да | Краткое название митапа |
| Описание | Нет | Подробная программа и информация |
| Дата и время | Да | Дата, время начала (с часовым поясом) |
| Место | Да | Адрес или название площадки |
| Город | Нет | Для фильтрации в каталоге |
| Тема | Нет | Python, DevOps, Design, … |
| Лимит участников | Да | Максимальное количество регистраций |

3. Сохраните событие. Оно будет в статусе **«Черновик»**
4. Когда всё готово — нажмите **«Опубликовать»** (статус → `published`)

#### Редактирование события

- Любые изменения доступны **до начала события**
- После публикации изменения сразу видны участникам
- Для отмены события установите статус `cancelled`

#### Сканирование QR-кодов

1. На входе в мероприятие откройте раздел **«Сканировать QR»**
2. Разрешите доступ камере
3. Поднесите QR-билет участника к камере
4. При успешном сканировании:
   - Экран позеленеет — участник отмечен
   - Участнику автоматически начислятся баллы
5. При ошибке (подделанный или чужой QR) — экран покраснеет

#### Управление мерчем

1. В панели организатора перейдите в **«Управление мерчем»**
2. Нажмите **«Добавить товар»**, заполните: название, описание, цену (в баллах), количество, категорию
3. Загрузите фото товара (JPEG/PNG, до 5 МБ)
4. Для редактирования — нажмите на товар → **«Редактировать»**
5. Для снятия с продажи — **«Архивировать»** (мягкое удаление)

---

## Тестирование

### Запуск тестов локально

```bash
cd backend

# Установить зависимости (если ещё не установлены)
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Запустить тесты
pytest app/tests/ -v
```

### Покрытие тестами

| Файл | Что тестируется |
|---|---|
| `test_auth.py` | Регистрация, логин, дублирующийся email, JWT, /me |
| `test_events.py` | Создание события, запрет для участника, список |
| `test_registrations.py` | HMAC QR-токен (генерация, верификация, подмена) |
| `test_merch.py` | Создание товара, заказ с недостаточным балансом |

Тесты используют **SQLite in-memory** — внешние сервисы не нужны.

### Пример запуска

```
$ pytest app/tests/ -v

collected 14 items

app/tests/test_auth.py::test_register                        PASSED
app/tests/test_auth.py::test_register_duplicate              PASSED
app/tests/test_auth.py::test_login_success                   PASSED
app/tests/test_auth.py::test_login_wrong_password            PASSED
app/tests/test_auth.py::test_me                              PASSED
app/tests/test_events.py::test_create_event                  PASSED
app/tests/test_events.py::test_create_event_forbidden        PASSED
app/tests/test_events.py::test_list_events_empty             PASSED
app/tests/test_merch.py::test_create_and_list_merch          PASSED
app/tests/test_merch.py::test_order_insufficient_points      PASSED
app/tests/test_registrations.py::test_qr_token_roundtrip     PASSED
app/tests/test_registrations.py::test_qr_token_tampered      PASSED
app/tests/test_registrations.py::test_qr_token_invalid       PASSED
app/tests/test_registrations.py::test_register_nonexistent   PASSED

14 passed in 39.91s
```

---

## Развёртывание

### Production-checklist

- [ ] Сменить `JWT_SECRET` на случайную строку ≥ 32 символов
- [ ] Установить `APP_ENV=production`
- [ ] Сменить пароли PostgreSQL, MinIO
- [ ] Настроить SMTP (SendGrid или корпоративный сервер)
- [ ] Настроить Nginx с TLS-сертификатом (Let's Encrypt)
- [ ] Ограничить порты — наружу только 80/443
- [ ] Включить `MINIO_USE_SSL=true` или использовать AWS S3
- [ ] Настроить резервное копирование PostgreSQL (pg_dump по расписанию)

### Миграции БД

```bash
# Создать новую миграцию (после изменений в models.py)
docker compose exec backend alembic revision --autogenerate -m "описание"

# Применить все миграции
docker compose exec backend alembic upgrade head

# Откатить одну миграцию
docker compose exec backend alembic downgrade -1
```

### Масштабирование

Для горизонтального масштабирования backend достаточно увеличить количество реплик:

```yaml
# docker-compose.yml
backend:
  deploy:
    replicas: 4
```

Все воркеры stateless — сессии хранятся в JWT, кэш в Redis.
