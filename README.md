# Surbus

Сервис аналитики пунктуальности городского транспорта. Репозиторий содержит
backend на FastAPI, реализующий протокол команд контроллера
`Api10CommonController`.

## Возможности

- Асинхронный SQLAlchemy 2.0 + Alembic.
- SQLite для локальной разработки и PostgreSQL для production через одну
  переменную окружения.
- Строгая валидация запросов и единый конверт ответа команд.
- Документированные эндпоинты (OpenAPI/Swagger).
- Тесты всех эндпоинтов, авторизации, фильтрации/пагинации и геопоиска.

## Стек

| Слой | Технологии |
| --- | --- |
| HTTP | FastAPI, Uvicorn |
| Валидация | Pydantic v2, pydantic-settings |
| БД | SQLAlchemy 2.0 (async), Alembic, aiosqlite, psycopg 3 |
| Тесты | pytest, anyio, httpx |
| Качество кода | Ruff, mypy |

## Структура

```text
backend/
├── alembic/                  # миграции и окружение Alembic
├── app/
│   ├── api/
│   │   ├── deps.py           # FastAPI-зависимости
│   │   └── v1/
│   │       ├── endpoints/    # обработчики команд
│   │       └── router.py     # сборка роутеров
│   ├── core/                 # настройки, перечисления, геоутилиты
│   ├── db/                   # Base, engine, фабрика сессий
│   ├── models/               # ORM-модели
│   ├── repositories/         # SQL-запросы
│   ├── schemas/              # Pydantic-схемы запросов/ответов
│   ├── services/             # бизнес-логика и авторизация
│   ├── cli.py                # консольные команды
│   └── main.py               # точка входа приложения
└── tests/                    # pytest
```

## Быстрый старт

Требуется Python 3.12+.

```bash
cd backend

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -e ".[dev]"
cp .env.example .env

alembic upgrade head               # создать схему БД
python -m app.cli seed-demo        # необязательно: демо-окна и адреса
uvicorn app.main:app --reload
```

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>
- Health-check: <http://127.0.0.1:8000/health>

## Конфигурация

Значения читаются из переменных окружения с префиксом `SURBUS_` и из `.env`.
Вложенные параметры задаются через `__`.

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `SURBUS_DATABASE_URL` | `sqlite+aiosqlite:///./surbus.db` | URL БД для приложения |
| `SURBUS_SQL_ECHO` | `false` | Логировать SQL |
| `SURBUS_API_V1_PREFIX` | `/api/v1` | Префикс версионированного API |
| `SURBUS_ADDRESS_SEARCH_RADIUS_M` | `500` | Радиус поиска адреса, метры |
| `SURBUS_ADDRESS_SEARCH_LIMIT` | `500` | Лимит кандидатов геопоиска |
| `SURBUS_CONTROLLER__TYPE` | `Api10CommonController` | Тип контроллера |
| `SURBUS_CONTROLLER__ID` | `23` | Номер контроллера (`ct`) |
| `SURBUS_CONTROLLER__REG` | `86002` | Регион (`reg`) |
| `SURBUS_CONTROLLER__T` | `11111111-…-8a50a1d38366` | Токен (`t`) |
| `SURBUS_TRANSPORT_PORTAL_CONTROLLER__TYPE` | `Api10TransportPortalController` | Тип контроллера транспортного портала |
| `SURBUS_TRANSPORT_PORTAL_CONTROLLER__ID` | `26` | Номер контроллера (`ct`) |
| `SURBUS_TRANSPORT_PORTAL_CONTROLLER__REG` | `86002` | Регион (`reg`) |
| `SURBUS_TRANSPORT_PORTAL_CONTROLLER__T` | `11111111-…-8a50a1d38366` | Токен (`t`) |

Элемент конфигурации сервера:

```xml
<controller type="Api10CommonController" id="23" reg="86002"
            t="11111111-50b3-4fec-b922-8a50a1d38366"/>

<controller type="Api10TransportPortalController" id="26" reg="86002"
            t="11111111-50b3-4fec-b922-8a50a1d38366"/>
```

Им соответствуют `app.core.config.ControllerSettings` и настройки
`SURBUS_CONTROLLER__*` / `SURBUS_TRANSPORT_PORTAL_CONTROLLER__*`. Учётные
данные проверяются на каждом запросе: `t` сравнивается в постоянном времени
(`hmac.compare_digest`), затем проверяются `ct` и `reg`.

### SQLite → PostgreSQL

Приложение использует один и тот же асинхронный URL; Alembic автоматически
преобразует его в синхронный для миграций.

```bash
export SURBUS_DATABASE_URL=postgresql+psycopg://surbus:surbus@localhost:5432/surbus
alembic upgrade head
uvicorn app.main:app --reload
```

## API

Команды доступны по «протокольным» путям и по версионированным алиасам:

- `POST /loadSystemWindows` и `POST /api/v1/loadSystemWindows`
- `POST /getAddressByPosition` и `POST /api/v1/getAddressByPosition`
- `POST /getVehicleForecasts.php` и `POST /api/v1/getVehicleForecasts.php`
- `POST /getStationForecasts.php` и `POST /api/v1/getStationForecasts.php`
- `POST /getStationSchedules.php` и `POST /api/v1/getStationSchedules.php`
- `POST /getRoutes.php` и `POST /api/v1/getRoutes.php`
- `POST /getStationRoutes.php` и `POST /api/v1/getStationRoutes.php`
- `POST /getRouteById.php` и `POST /api/v1/getRouteById.php`
- `POST /likeWebClaim.php` и `POST /api/v1/likeWebClaim.php`
- `POST /dislikeWebClaim.php` и `POST /api/v1/dislikeWebClaim.php`

Тело запроса — `application/json`. Общие поля:

| Поле | Тип | Описание |
| --- | --- | --- |
| `t` | string | Токен контроллера |
| `ct` | integer | Номер контроллера |
| `cd` | string | Название команды |
| `reg` | integer | Идентификатор региона |
| `data` | object | Параметры команды |

Ошибки авторизации возвращаются с HTTP 200 и полем `r`:

| `r` | Причина | `reason` |
| --- | --- | --- |
| `no auth` | Неверный токен | `invalid_token` |
| `denied` | Неизвестный контроллер | `unknown_controller` |
| `denied` | Неизвестный регион | `unknown_region` |

Синтаксические ошибки (неизвестная команда, неверные типы, выход за границы)
возвращаются штатным для FastAPI кодом 422.

### 1. `POST /loadSystemWindows`

Возвращает окна из таблицы `system_windows`.

```bash
curl -X POST http://127.0.0.1:8000/loadSystemWindows \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 23,
    "cd": "loadSystemWindows",
    "reg": 86002,
    "data": {
      "filter": [{"field": "name", "operator": "contains", "value": "Мар"}],
      "sort": [{"field": "name", "direction": "asc"}],
      "skip": 0,
      "take": 50,
      "requireTotalCount": true
    }
  }'
```

Пример ответа:

```json
{
  "r": "ok",
  "reason": null,
  "message": null,
  "data": {
    "entities": [
      {"id": 2, "name": "Маршруты", "icon": "route", "url": "/routes"}
    ],
    "totalCount": 1
  }
}
```

Поддерживаются:

- `filter` — список условий, объединяемых `AND`;
- операторы `eq`, `ne`, `contains`, `startswith`, `endswith`, `gt`, `gte`,
  `lt`, `lte`, `in`; строковые операторы (`contains`/`startswith`/`endswith`)
  допустимы только для `name`, `icon`, `url`;
- `sort` — список правил `asc`/`desc`; при отсутствии сортировки по `id`
  добавляется стабильная сортировка по возрастанию `id`;
- `skip`/`take` — пагинация, `take` не больше 1000;
- `requireTotalCount` — вернуть `totalCount` с учётом фильтров.

### 2. `POST /getAddressByPosition`

Определяет ближайший сохранённый адрес в радиусе
`SURBUS_ADDRESS_SEARCH_RADIUS_M` (по умолчанию 500 м).

```bash
curl -X POST http://127.0.0.1:8000/getAddressByPosition \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 23,
    "cd": "getAddressByPosition",
    "reg": 86002,
    "data": {"lat": 61.00418, "lng": 69.00195}
  }'
```

Успешный ответ — компоненты адреса без конверта:

```json
{
  "houseNumber": "1",
  "road": "улица Мира",
  "cityDistrict": null,
  "city": "Ханты-Мансийск",
  "village": null,
  "state": "Ханты-Мансийский автономный округ — Югра",
  "region": "Ханты-Мансийский автономный округ — Югра",
  "postcode": "628011",
  "country": "Россия"
}
```

Если адрес не найден, возвращается объект со всеми полями `null`. При ошибке
авторизации возвращается конверт `{ "r": ..., "reason": ..., "message": ... }`
с HTTP 200.

### REST-эндпоинты

Для доверенных клиентов (frontend, внутренние сервисы) доступны REST-ресурсы.
Они опубликованы только под `/api/v1` и **не требуют** передачи `t`, `ct` и
`reg`: учётные данные контроллера берутся из конфигурации сервера
(`SURBUS_CONTROLLER__*`). Протокольные `POST`-эндпоинты при этом сохранены
для `Api10CommonController`.

#### `GET /api/v1/system-windows`

Возвращает страницу окон и общее количество записей с учётом фильтров.

| Параметр | Тип | По умолчанию | Описание |
| --- | --- | --- | --- |
| `skip` | integer | `0` | Сколько записей пропустить |
| `take` | integer | все | Сколько вернуть (не более 1000) |
| `sort` | string | `id` | Поле сортировки: `id`, `name`, `icon`, `url` |
| `order` | string | `asc` | Направление: `asc` или `desc` |
| `name` | string | — | Подстрока названия без учёта регистра |
| `url` | string | — | Точное совпадение пути |

```bash
curl 'http://127.0.0.1:8000/api/v1/system-windows?sort=name&order=asc&take=50'
```

```json
{
  "items": [
    {"id": 2, "name": "Маршруты", "icon": "route", "url": "/routes"}
  ],
  "total": 1
}
```

Сложная фильтрация и множественная сортировка доступны через
`POST /loadSystemWindows`.

#### `GET /api/v1/addresses/nearest`

Возвращает ближайший сохранённый адрес для координат. Параметры `lat` и `lng`
обязательны. Если в радиусе поиска адрес не найден, возвращается HTTP 404.

```bash
curl 'http://127.0.0.1:8000/api/v1/addresses/nearest?lat=61.00418&lng=69.00195'
```

Успешный ответ совпадает по формату с `POST /getAddressByPosition`.

Поскольку REST-эндпоинты не проверяют токен контроллера, публиковать их в
открытый доступ без собственной аутентификации (reverse proxy, API-gateway
или будущий слой пользовательских токенов) не следует.

## Транспортный портал

Команды контроллера `Api10TransportPortalController` (`ct = 26`). Данные
хранятся в таблицах `vehicle_forecasts`, `station_forecasts`,
`station_schedules`, `routes`, `route_subroutes`, `route_points`,
`route_stations` и `station_routes`. Протокольные команды доступны как по
исходным путям, так и под `/api/v1`; учётные данные проверяются по настройкам
`SURBUS_TRANSPORT_PORTAL_CONTROLLER__*`.

### `POST /getVehicleForecasts.php`

Прогнозы прибытия транспортного средства к остановкам. Параметр `deviceCode`
необязателен: без него возвращаются прогнозы всех устройств.

```bash
curl -X POST http://127.0.0.1:8000/getVehicleForecasts.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 26,
    "cd": "getVehicleForecasts.php",
    "reg": 86002,
    "data": {"deviceCode": "A1"}
  }'
```

Ответ — конверт `{ "r": "ok", "data": [...] }`; элементы `data` содержат
`arrt`, `stid`, `stname`, `stdescr`, `lat`, `lng`, `dir`.

### `POST /getStationForecasts.php`

Прогнозы прибытия транспортных средств к остановке. Параметр `sid`
необязателен: без него возвращаются прогнозы всех остановок.

```bash
curl -X POST http://127.0.0.1:8000/getStationForecasts.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 26,
    "cd": "getStationForecasts.php",
    "reg": 86002,
    "data": {"sid": 10}
  }'
```

Элементы `data` содержат `stationId`, `deviceCode`, `routeId`,
`routeShortName`, `routeName`, `routeNumber`, `routeTypeId`, `subrouteId`,
`lastStation`, `whereGo`, `arrivalTimeInSec`, `typeId`, `vehicleTagIds`.

### `POST /getStationSchedules.php`

Расписание остановки для маршрута и даты. Поля `sid`, `date` (ISO 8601,
`YYYY-MM-DD`) и `rid` обязательны.

```bash
curl -X POST http://127.0.0.1:8000/getStationSchedules.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 26,
    "cd": "getStationSchedules.php",
    "reg": 86002,
    "data": {"sid": 10, "date": "2026-11-28", "rid": 5}
  }'
```

Элементы `data` содержат `id`, `scheduleElementId`, `stationId`, `time`,
`ord`.

### `POST /getRoutes.php`

Список маршрутов с поиском по строке `q` (название, короткое название,
начальная и конечная остановки; условие `contains`), сортировкой и
постраничной выдачей.

```bash
curl -X POST http://127.0.0.1:8000/getRoutes.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 26,
    "cd": "getRoutes.php",
    "reg": 86002,
    "data": {
      "q": "Центр",
      "sort": [{"fieldName": "name", "isDesc": false}],
      "skip": 0,
      "take": 50
    }
  }'
```

Элементы `data` содержат `id`, `name`, `number`, `routeTypeId`, `shortName`,
`fromStation`, `toStation`, `tags`, `companyName`, `price`.

### `POST /getStationRoutes.php`

Маршруты, проходящие через остановку `sid` (обязателен).

```bash
curl -X POST http://127.0.0.1:8000/getStationRoutes.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 26,
    "cd": "getStationRoutes.php",
    "reg": 86002,
    "data": {"sid": 10}
  }'
```

Элементы `data` содержат `id`, `name`, `shortName`, `number`, `routeTypeId`,
`routeRegularTypeId`, `isActive`, `length`, `duration`, `note`.

### `POST /getRouteById.php`

Подробное описание маршрута. Поле `id` необязательно: без него возвращаются
все маршруты. Элементы `data` содержат `id`, `name`, `shortName`, `number`,
`fromStation`, `toStation`, `type`, `subroutes` (с `points` и `stations`),
`companyName`, `price`.

### REST-ресурсы транспортного портала

Опубликованы только под `/api/v1` и не требуют `t`/`ct`/`reg`:

| Метод | Путь | Параметры |
| --- | --- | --- |
| `GET` | `/api/v1/vehicle-forecasts` | `deviceCode` (необязательный) |
| `GET` | `/api/v1/station-forecasts` | `sid` (необязательный) |
| `GET` | `/api/v1/station-schedules` | `sid`, `date`, `rid` (обязательные) |
| `GET` | `/api/v1/routes` | `q`, `sort`, `order`, `skip`, `take` |
| `GET` | `/api/v1/routes/{route_id}` | `route_id` в пути |
| `GET` | `/api/v1/station-routes` | `sid` (обязательный) |

```bash
curl 'http://127.0.0.1:8000/api/v1/vehicle-forecasts?deviceCode=A1'
curl 'http://127.0.0.1:8000/api/v1/station-forecasts?sid=10'
curl 'http://127.0.0.1:8000/api/v1/station-schedules?sid=10&date=2026-11-28&rid=5'
curl 'http://127.0.0.1:8000/api/v1/routes?q=Центр&sort=name&order=asc&take=50'
curl 'http://127.0.0.1:8000/api/v1/routes/1'
curl 'http://127.0.0.1:8000/api/v1/station-routes?sid=10'
```

## Оценки обращений

Команды `likeWebClaim.php` и `dislikeWebClaim.php` выставляют обращению
оценку «за» или «против» от имени пользователя `wuid`. В спецификации тип
контроллера не указан, поэтому команды обслуживаются общим контроллером
`Api10CommonController` (`ct = 23`) с проверкой `t`, `ct` и `reg`.

`wuid` и `webClaimId` обязательны. Голос идемпотентен: повторная оценка тем
же значением не создаёт новую запись, а смена оценки (`like` → `dislike`)
заменяет предыдущую.

```bash
curl -X POST http://127.0.0.1:8000/likeWebClaim.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 23,
    "cd": "likeWebClaim.php",
    "reg": 86002,
    "data": {"wuid": 1, "webClaimId": 10}
  }'
```

Состав объекта `data` в спецификации не описан, поэтому возвращается итог
голосования по обращению:

```json
{
  "r": "ok",
  "data": {"webClaimId": 10, "likes": 1, "dislikes": 0, "value": 1}
}
```

`value` — текущая оценка пользователя: `1` — «за», `-1` — «против».

REST-варианты доступны только под `/api/v1` и не требуют `t`/`ct`/`reg`;
идентификатор пользователя передаётся параметром `wuid`:

| Метод | Путь | Параметры |
| --- | --- | --- |
| `POST` | `/api/v1/web-claims/{web_claim_id}/like` | `wuid` (обязательный) |
| `POST` | `/api/v1/web-claims/{web_claim_id}/dislike` | `wuid` (обязательный) |

```bash
curl -X POST 'http://127.0.0.1:8000/api/v1/web-claims/10/like?wuid=1'
```

## Разделы Swagger

В Swagger UI протокольные команды (пути как в спецификации, например
`/likeWebClaim.php`) и собственные REST-ресурсы (`/api/v1/...`) разнесены по
разным категориям:

- `Protocol: System windows`, `Protocol: Address`, `Protocol: Transport portal`,
  `Protocol: Web claims` — команды протокола;
- `REST API: System windows`, `REST API: Address`, `REST API: Transport portal`,
  `REST API: Web claims` — REST-ресурсы.

## Тесты

```bash
cd backend
make test          # pytest
make test-cov      # покрытие
```

Покрыто:

- оба эндпоинта (успешный сценарий, версионированный путь);
- REST-эндпоинты `GET /api/v1/system-windows` и
  `GET /api/v1/addresses/nearest`;
- команды и REST-ресурсы транспортного портала, включая проверку `ct = 26`;
- поиск, сортировка и пагинация маршрутов, вложенные подмаршруты/точки/остановки;
- оценки обращений: создание голоса, идемпотентность, смена оценки,
  агрегация по пользователям и разделение по обращениям, REST-варианты;
- разделение протокольных команд и REST-ресурсов по тегам Swagger;
- проверка токена, номера контроллера и региона;
- валидация тел запросов (422);
- фильтрация, сортировка, пагинация, `totalCount`;
- выбор ближайшего адреса, пустой результат, границы координат;
- геоутилиты (haversine, bounding box, антимеридиан);
- health-check и наличие эндпоинтов в OpenAPI.

## Миграции

```bash
alembic upgrade head
alembic revision --autogenerate -m "add table"
alembic check
alembic downgrade -1
```

Первичная миграция создаёт таблицы `system_windows` и `address_points` с
индексами, миграция `20261128_0002` — таблицы `vehicle_forecasts`,
`station_forecasts` и `station_schedules`, миграция `20261128_0003` —
таблицы маршрутов `routes`, `route_subroutes`, `route_points`,
`route_stations` и `station_routes`, миграция `20261128_0004` — таблицу
оценок обращений `web_claim_votes` с уникальным ограничением по паре
(`wuid`, `web_claim_id`). Модели используют `BigInteger` на
PostgreSQL и `Integer` на SQLite, поэтому автоинкремент корректно работает в
обеих СУБД.

## Docker

```bash
cd backend
cp .env.example .env
docker compose up --build
docker compose exec api python -m app.cli seed-demo
```

При старте контейнер применяет миграции (`alembic upgrade head`), затем
запускает Uvicorn. PostgreSQL поднимается сервисом `db`.

## Принятые проектные решения

- **Серверная сторона протокола.** Приложение принимает команды и валидирует
  `t`/`ct`/`reg` по конфигурации контроллера; внешние геокодеры не вызываются.
- **Данные в БД.** Окна хранятся в `system_windows`, адреса — в
  `address_points`. Таблицу адресов можно наполнить импортом или
  `seed-demo`.
- **Данные транспортного портала.** Прогнозы и расписания хранятся в
  `vehicle_forecasts`, `station_forecasts` и `station_schedules`, маршруты —
  в `routes` с подмаршрутами, точками и остановками. Поле `time`
  расписания хранится строкой (`HH:MM`), поскольку состав вложенного объекта
  в спецификации не описан. `vehicleTagIds` и `tags` хранятся в JSON-колонках.
- **Обратный геокодинг без PostGIS.** Кандидаты отбираются запросом по
  bounding box, затем ранжируются точной формулой haversine в Python. Это
  сохраняет переносимость между SQLite и PostgreSQL; при больших объёмах
  данных на PostgreSQL имеет смысл перейти на PostGIS и индекс GiST.
- **Формат ответа `getAddressByPosition`.** По спецификации успешный ответ —
  «плоский» объект адреса; конверт используется только для ошибок
  авторизации.
- **Дублирование путей.** Протокольные пути сохранены без префикса для
  совместимости с существующими клиентами, а `/api/v1/...` — для новых.
  REST-ресурсы (`GET /api/v1/system-windows`, `GET /api/v1/addresses/nearest`)
  доступны только под версионированным префиксом. В Swagger UI протокольные
  команды и REST-ресурсы разнесены по разным категориям (`Protocol: …` и
  `REST API: …`).
- **Оценки обращений.** `likeWebClaim.php`/`dislikeWebClaim.php` обслуживаются
  общим контроллером (`ct = 23`), поскольку тип контроллера в спецификации не
  указан. Голоса хранятся в `web_claim_votes`: уникальная пара
  (`wuid`, `web_claim_id`) делает голос идемпотентным, а смена оценки заменяет
  предыдущую. Состав `data` в ответе не описан, поэтому возвращается итог
  голосования (`webClaimId`, `likes`, `dislikes`, `value`).
- **Токен в REST-эндпоинтах.** Клиент не передаёт `t`/`ct`/`reg`: сервер сам
  использует настроенного контроллера. Это уместно для доверенных
  first-party клиентов; внешняя аутентификация остаётся задачей deployment-слоя.
- **`filter`/`sort`.** Реализован безопасный белый список полей и операторов;
  условия объединяются через `AND`.

## Разработка

```bash
make format   # ruff format + ruff --fix
make lint     # ruff + mypy
make run      # uvicorn с --reload
```
