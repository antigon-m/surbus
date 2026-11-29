# Surbus

Сервис аналитики пунктуальности городского транспорта. Монорепозиторий:

- **backend** — FastAPI, реализует протокол команд контроллеров Api10,
  хранит справочники и историю GPS, считает статистику;
- **frontend** — React + Vite + Leaflet: карта маршрутов, движение транспорта
  и дашборд пунктуальности;
- **deploy** — nginx, supervisord и точка входа для сборки всего проекта в
  один контейнер.

В production фронтенд, backend и nginx работают в одном образе, PostgreSQL —
внешний сервис.

## Возможности

- Асинхронный SQLAlchemy 2.0 + Alembic.
- SQLite для локальной разработки и PostgreSQL для production через одну
  переменную окружения.
- Строгая валидация запросов и единый конверт ответа команд.
- Фоновый сбор GPS-наблюдений транспорта с портала и история для статистики.
- Документированные эндпоинты (OpenAPI/Swagger).
- Веб-интерфейс: карта маршрутов, слой транспорта, дашборд пунктуальности и
  рейтинг перевозчиков.
- Тесты всех эндпоинтов, авторизации, фильтрации/пагинации и геопоиска.

## Стек

| Слой | Технологии |
| --- | --- |
| HTTP | FastAPI, Uvicorn |
| Валидация | Pydantic v2, pydantic-settings |
| БД | SQLAlchemy 2.0 (async), Alembic, aiosqlite, psycopg 3 |
| Фронтенд | React 19, TypeScript, Vite, Leaflet |
| Тесты | pytest, anyio, httpx |
| Качество кода | Ruff, mypy |
| Деплой | Docker (multi-stage), nginx, supervisord, Let's Encrypt |

## Структура

```text
surbus/
├── backend/                    # FastAPI-сервис
│   ├── alembic/                # миграции и окружение Alembic
│   ├── app/
│   │   ├── api/v1/endpoints/   # обработчики команд и REST
│   │   ├── core/               # настройки, перечисления, геоутилиты
│   │   ├── db/models/          # ORM-модели
│   │   ├── repositories/       # SQL-запросы
│   │   ├── schemas/            # Pydantic-схемы
│   │   ├── services/           # бизнес-логика, синхронизация, аналитика
│   │   ├── cli.py              # seed-demo, sync-portal, collect
│   │   └── main.py             # точка входа
│   ├── scripts/                # туннель к БД, миграция SQLite→PostgreSQL
│   └── tests/                  # pytest
├── frontend/                   # React + Vite + Leaflet
│   ├── src/
│   │   ├── app/                # оболочка интерфейса и фильтры
│   │   ├── map/                # Leaflet, линии, маркеры, тайлы
│   │   ├── transport/          # REST-клиент, каталог, опрос GPS
│   │   ├── analytics/          # дашборд, рейтинг, матрица, перевозчики
│   │   └── demo/               # синтетические данные для режима «Демо»
│   ├── public/                 # демо-снимок и тайлы (map-tiles в .gitignore)
│   └── scripts/                # загрузка тайлов
├── deploy/                     # nginx, supervisord, entrypoint
├── Dockerfile                  # фронтенд → python + nginx (один образ)
├── docker-compose.yml          # один контейнер, внешняя PostgreSQL
├── .env.example                # переменные развёртывания
└── README.md
```

Документация по частям: [backend/README.md](backend/README.md),
[frontend/README.md](frontend/README.md), [deploy/README.md](deploy/README.md).

## Быстрый старт

Локальная разработка — два процесса: API (uvicorn) и Vite. Требуется Python
3.12+ и Node.js 22+.

### Backend

```bash
cd backend

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -e ".[dev]"
cp .env.example .env

python -m alembic upgrade head      # создать схему БД
python -m app.cli seed-demo        # необязательно: демо-окна, адреса и пользователь
python -m app.cli sync-portal --what all  # реальные данные портала (см. ниже)
uvicorn app.main:app --reload
```

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>
- Health-check: <http://127.0.0.1:8000/health>

### Frontend

```bash
cd frontend
npm ci
cp .env.example .env.local          # SURBUS_API_ORIGIN=http://127.0.0.1:8000
npm run dev
```

Vite проксирует `/api/v1/` на `SURBUS_API_ORIGIN`. Прод-сборка (`npm run
build`) использует относительный `/api/v1`, поэтому в контейнере фронтенд и
API работают на одном домене без настройки адреса. Детали — в
[frontend/README.md](frontend/README.md).

## Конфигурация

Значения читаются из переменных окружения с префиксом `SURBUS_` и из `.env`.
Вложенные параметры задаются через `__`.

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `SURBUS_DATABASE_URL` | `sqlite+aiosqlite:///./surbus.db` | URL БД; относительный путь SQLite считается от `backend/` |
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
| `SURBUS_PORTAL__BASE_URL` | `https://bus.admsurgut.ru/php/apiRequest.php` | Адрес команд портала для `sync-portal` |
| `SURBUS_PORTAL__CT` | `26` | Номер контроллера источника (`ct`) |
| `SURBUS_PORTAL__REG` | `86002` | Регион источника (`reg`) |
| `SURBUS_PORTAL__T` | `11111111-…-8a50a1d38366` | Публичный токен портала |
| `SURBUS_PORTAL__TIMEOUT_S` | `30` | Таймаут HTTP-запроса, секунды |
| `SURBUS_PORTAL__CONNECT_TIMEOUT_S` | `10` | Таймаут установки соединения с порталом, секунды |
| `SURBUS_PORTAL__ANIMATION_BATCH` | `100` | Сколько `rids` отправлять в одном запросе анимации |
| `SURBUS_COLLECTOR__ENABLED` | `false` | Запускать сбор GPS при старте приложения |
| `SURBUS_COLLECTOR__INTERVAL_S` | `30` | Пауза между опросами портала, секунды |
| `SURBUS_COLLECTOR__ROUTE_BATCH` | `100` | Сколько `rids` уходит в одном запросе анимации |
| `SURBUS_COLLECTOR__STORE_HISTORY` | `true` | Сохранять историю в `vehicle_positions` |
| `SURBUS_COLLECTOR__ANIMATION_RETENTION_MINUTES` | `30` | Срок хранения текущих анимаций (`0` — не удалять) |
| `SURBUS_COLLECTOR__POSITIONS_RETENTION_DAYS` | `0` | Глубина истории GPS (`0` — хранить всё) |
| `SURBUS_COLLECTOR__FORECAST_ENABLED` | `false` | Обновлять прогнозы прибытия в фоне |
| `SURBUS_COLLECTOR__FORECAST_INTERVAL_S` | `600` | Пауза между обновлениями прогнозов, секунды |
| `SURBUS_COLLECTOR__FORECAST_CONCURRENCY` | `4` | Сколько запросов прогнозов выполнять параллельно |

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
преобразует его в синхронный для миграций. Относительный путь SQLite
(`sqlite+aiosqlite:///./surbus.db`) разрешается от каталога `backend`, а не от
текущего каталога процесса, поэтому база всегда одна и та же — независимо от
того, откуда запущены приложение и Alembic. Файл `.env` также читается из
`backend/`.

```bash
export SURBUS_DATABASE_URL=postgresql+psycopg://surbus:surbus@localhost:5432/surbus
python -m alembic upgrade head
uvicorn app.main:app --reload
```

Если в пароле есть символы URL (`@`, `:`, `/`), их нужно закодировать:
`COOL1337@busmaster` → `COOL1337%40busmaster`. После смены URL полезно
выполнить `python -m alembic check`: команда подтверждает, что схема в БД
совпадает с моделями. Для переноса данных из существующей SQLite-базы есть
утилита `python -m scripts.migrate_sqlite_to_postgres` (см. docstring модуля).

### БД за VPN: обёртка `scripts.tunneled`

Если весь трафик завёрнут в VPN/прокси и прямой TCP до порта PostgreSQL
недоступен, команду можно запустить через обёртку, которая поднимает
локальный TCP-туннель к БД и подставляет его адрес в `SURBUS_DATABASE_URL`
только для дочернего процесса:

```bash
python -m scripts.tunneled --bind-device wlan0 --bind-address 10.42.0.190 \
    -- uvicorn app.main:app --reload --port 8000
python -m scripts.tunneled --bind-device wlan0 --bind-address 10.42.0.190 \
    -- python -m app.cli collect --once
```

Для локальной БД туннель не поднимается и команда запускается как есть.
`--bind-device`/`--bind-address` привязывают исходящее соединение к
физическому интерфейсу в обход VPN; вместо них можно указать
`--proxy 127.0.0.1:10809` для HTTP `CONNECT`-прокси. В Makefile есть готовые
цели `run-tunneled`, `collect-tunneled`, `collect-once-tunneled`:

```bash
make run-tunneled BIND_DEVICE=wlan0 BIND_ADDRESS=10.42.0.190
```

## Наполнение данными из портала

Локальная БД по умолчанию пуста, а все команды читают только её — без
импорта `POST /getRoutes.php` и родственные эндпоинты вернут пустые списки.
Утилита `sync-portal` забирает реальные данные
[портала Сургута](https://bus.admsurgut.ru) теми же командами Api10 и
идемпотентно пишет их в БД: повторный запуск обновляет записи по
идентификатору, а не дублирует их.

```bash
python -m app.cli sync-portal --what reference   # регионы, остановки, маршруты, связи
python -m app.cli sync-portal --what news        # новости и тэги
python -m app.cli sync-portal --what animation   # текущая анимация движения ТС
python -m app.cli sync-portal --what schedules   # эталонные расписания
python -m app.cli sync-portal --what forecasts   # прогнозы прибытия
python -m app.cli sync-portal --what all         # всё перечисленное
python -m app.cli check-portal                   # доступен ли портал с этого хоста
```

Если `sync-portal`/`collect` пишут «Ошибка сети …» без подробностей, запустите
`check-portal`: команда проверяет DNS-разрешение и выполняет одну читающую
команду `getRegions.php`, печатая тип ошибки и её причину. Если проба
проходит, а синхронизация нет — проблема не в сети, а в объёме запросов или
тайм-аутах.

| Флаг | Назначение |
| --- | --- |
| `--what {all,reference,news,animation,schedules,forecasts}` | Что синхронизировать (по умолчанию `all`) |
| `--skip-station-routes` | Не запрашивать связи остановка→маршрут (≈457 запросов) |
| `--station-limit N` | Ограничить число остановок для связей |
| `--rids 32,480` | Ограничить маршруты для reference/animation |
| `--batch-size N` | Сколько `rids` уходит в одном запросе анимации |
| `--no-prune` | Не удалять анимации, которых нет в ответе |
| `--tag-entity-type ID` | Тип сущности для `getTags.php` (можно повторять) |
| `--schedule-limit N` | Ограничить число маршрутов при импорте расписаний |
| `--forecast-limit N` | Ограничить число остановок при импорте прогнозов |
| `--forecast-concurrency N` | Сколько запросов прогнозов выполнять параллельно (по умолчанию 8) |
| `--no-vehicle-forecasts` | Не запрашивать прогнозы по отдельным ТС |
| `--base-url`, `--ct`, `--reg`, `--token` | Переопределить параметры источника |

**Что импортируется:** регионы, остановки, маршруты с подмаршрутами,
точками и остановками, связи остановка→маршрут, новости с тэгами,
анимация движения транспорта, эталонные расписания и прогнозы прибытия.

**Что не импортируется:** опросы и информация о ТС. `system_windows` и
`address_points` — локальные данные, на портале их нет (для демонстрации
есть `seed-demo`).

Токен портала публичный: он берётся из `localConfig.js` сайта и совпадает с
дефолтом `ControllerSettings`, поэтому авторизация не требуется. Источник
настраивается переменными `SURBUS_PORTAL__*` (см. таблицу выше). Анимацию
удобно обновлять по cron раз в минуту: полная синхронизация связей
остановка→маршрут делает сотни запросов и нужна только при изменении
маршрутной сети.

### Постоянный сбор GPS

Для статистики недостаточно текущей анимации: нужен временной ряд. Коллектор
периодически вызывает `getVehiclesAnimation.php` и наполняет две таблицы:

- `vehicle_animations` — последнее состояние транспорта (его отдаёт
  `GET /api/v1/vehicles-animation`);
- `vehicle_positions` — история GPS-меток: координаты, скорость, курс, маршрут,
  статус, низкопольность и Wi-Fi.

Пара `device_code` + `nav_time` уникальна, поэтому повторный опрос не создаёт
дубликатов, а несколько процессов можно запускать без риска размножения
строк. Включение — `SURBUS_COLLECTOR__ENABLED=true` (по умолчанию `false`),
интервал — `SURBUS_COLLECTOR__INTERVAL_S`. Тот же такт можно выполнить вручную:

```bash
python -m app.cli collect --once              # один опрос и выход
python -m app.cli collect --interval 15      # цикл до Ctrl+C
python -m app.cli collect --once --no-history  # обновить только анимацию
```

Если БД доступна только через туннель (см. выше), используйте
`make collect-once-tunneled BIND_DEVICE=... BIND_ADDRESS=...` или обёртку
`python -m scripts.tunneled -- ... collect --once`.

Очистка: `ANIMATION_RETENTION_MINUTES` удаляет устаревшие анимации, чтобы
`maxkey` оставался монотонным, а `POSITIONS_RETENTION_DAYS` ограничивает
глубину истории (`0` — хранить всё). Историю отдаёт
`GET /api/v1/vehicles-positions`.

### Прогнозы прибытия

Источник прогнозов — сам портал: команда `getStationForecasts.php` (по
`sid` — идентификатору остановки) отдаёт для остановки список приближающихся
ТС с маршрутом, подмаршрутом и временем прибытия в секундах; команда
`getVehicleForecasts.php` (по `deviceCode`) — последовательность ближайших
остановок конкретного ТС. Архива прогнозов не существует: они описывают
только текущий момент, поэтому таблицы не копят историю, а заменяются при
каждой синхронизации.

- `station_forecasts` — источник `GET /api/v1/station-forecasts` и сверки
  `GET /api/v1/analytics/realtime` (отклонение прогноза от плана);
- `vehicle_forecasts` — источник `GET /api/v1/vehicle-forecasts`.

Разовое наполнение (обходит все остановки из БД, по умолчанию 8 запросов
параллельно):

```bash
python -m app.cli sync-portal --what forecasts
python -m app.cli sync-portal --what forecasts --forecast-limit 20   # отладка
```

Чтобы прогнозы обновлялись сами, включите фоновый коллектор — он работает
независимо от частого опроса анимации и по умолчанию обновляет прогнозы раз
в 5 минут:

```bash
SURBUS_COLLECTOR__FORECAST_ENABLED=true
SURBUS_COLLECTOR__FORECAST_INTERVAL_S=600
SURBUS_COLLECTOR__FORECAST_CONCURRENCY=4
```

Если по конкретной остановке запрос завершился ошибкой, её прежние строки
сохраняются — частичный сбой портала не обнуляет свежие данные.

## Статистика движения (аналитика)

Портал не отдаёт архив поездок: его команды (`getVehiclesAnimation.php`,
`getStationForecasts.php`) описывают только текущий момент. Поэтому статистика
считается по собственной истории GPS-наблюдений, которую накапливает коллектор
в таблице `vehicle_positions` (см. «Постоянный сбор GPS»).

Алгоритм (`app/services/analytics.py`):

1. Метки группируются по устройству и подмаршруту, а отрезок между двумя
   соседними метками проверяется на пересечение с геозоной остановки
   (радиус — `STOP_RADIUS_M`, по умолчанию 45 м). Метки с резким скачком
   координат, «залипанием» приёмника и точки вне линии исключаются из
   расчёта и учитываются в блоке дефектов (`bigJump`, `stuck`, `offRoute`,
   `gpsLoss`).
2. Посещения дедуплицируются (`VISIT_DEDUPE_S`), переводятся в местное время
   (`UTC_OFFSET_HOURS`, по умолчанию Сургут — UTC+5) и фильтруются по типу
   дня, части дня и направлению (`subrouteId`).
3. Для пары «маршрут — остановка» норма прибытия берётся из эталонного
   расписания (`reference_schedules`), если оно импортировано. Иначе это
   медиана фактических интервалов — она же остаётся метрикой регулярности.
   Отклонение прибытия от нормы даёт статус `onTime` / `late` / `early` при
   допуске `TOLERANCE_MINUTES` (±3 мин). Выпавшие и не наблюдавшиеся рейсы
   считаются только при наличии расписания.
4. Идентификаторы остановок сопоставляются со справочником `stations` по
   нормализованному имени и координатам — так же, как на фронтенде, поэтому
   ключи рейтингов и тепловой матрицы совпадают с идентификаторами на карте.
   Остановки вне справочника получают отрицательный идентификатор (FNV-1a).

Ограничения:

- эталонные расписания (`reference_schedules`) и прогнозы
  (`station_forecasts`) заполняются после синхронизации с порталом
  (`sync-portal --what schedules` / `--what forecasts`) или фоновым
  коллектором прогнозов; без расписания «пунктуальность по плану» не
  считается — показатель отражает регулярность движения относительно
  собственной медианы;
- история копится только с момента запуска коллектора: за прошлые месяцы
  данных нет, пока они не накопятся;
- за один запрос обрабатывается не более `MAX_POSITIONS` меток (по умолчанию
  500 000); при отсечении в ответе `meta.truncated = true`.

Эндпоинты:

- `GET /api/v1/analytics/overview` — отчёт за месяц: сводные показатели,
  интервалы, рейтинги маршрутов и остановок, тепловая матрица, распределение
  по часам, перевозчики и динамика по месяцам (`lookback`). Фильтр
  `subrouteId` ограничивает расчёт одним направлением;
- `GET /api/v1/analytics/trips` — детализация прибытий по ячейке матрицы
  (`month`, `day`, `group`, `id`);
- `GET /api/v1/analytics/export.csv` и `GET /api/v1/analytics/export.xlsx` —
  выгрузка того же отчёта с текущими фильтрами; строки упорядочены по модулю
  среднего отклонения;
- `GET /api/v1/analytics/realtime` — сверка свежих прогнозов портала с
  эталонным расписанием (окно `windowMinutes`, фильтр `routeId`).

Параметры `ANALYTICS` настраиваются переменными `SURBUS_ANALYTICS__*`
(`UTC_OFFSET_HOURS`, `STOP_RADIUS_M`, `TOLERANCE_MINUTES`, `MAX_POSITIONS`
и др.). Если за период нет наблюдений, отчёт возвращается пустым (`count = 0`,
`rate = null`), а панель «Аналитика» сообщает, сколько GPS-меток и прибытий
уже накоплено. Демо-данные в обычном режиме не подмешиваются: они включаются
только переключателем «Демо» или `VITE_ANALYTICS_SOURCE=demo`.

Норма прибытия берётся из эталонного расписания, если оно импортировано для
пары «маршрут — остановка» (`sync-portal --what schedules`), иначе — медиана
фактических интервалов (``planSources``). Выпавшие рейсы считаются на уровне
рейса: пропуск одного рейса сразу на нескольких остановках учитывается один
раз.

Расчёт кэшируется в памяти процесса (`TTLCache` в
`app/services/analytics_cache.py`): посещения остановок кэшируются по окну
времени и маршруту, готовые отчёты `overview` и `trips` — по параметрам
запроса. Время жизни задаёт `SURBUS_ANALYTICS__CACHE_TTL_S` (по умолчанию
30 с, `0` отключает кэш). Повторное открытие панели и смена фильтров в
пределах TTL не запускают пересчёт.

Полная геометрия маршрутов (`GET /api/v1/routes/geometry`) читается плоскими
срезами колонок без ORM и кэшируется в `app/services/route.py`; TTL задаёт
`SURBUS_ROUTE_GEOMETRY_CACHE_TTL_S` (по умолчанию 300 с, `0` отключает кэш).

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
- `POST /getStationSchedulesFull.php` и `POST /api/v1/getStationSchedulesFull.php`
- `POST /getRegions.php` и `POST /api/v1/getRegions.php`
- `POST /getStations.php` и `POST /api/v1/getStations.php`
- `POST /getTags.php` и `POST /api/v1/getTags.php`
- `POST /getNews.php` и `POST /api/v1/getNews.php`
- `POST /getNewsById.php` и `POST /api/v1/getNewsById.php`
- `POST /getVehiclesAnimation.php` и `POST /api/v1/getVehiclesAnimation.php`
- `POST /getVehicleInfo.php` и `POST /api/v1/getVehicleInfo.php`
- `POST /getPolls.php` и `POST /api/v1/getPolls.php`
- `POST /getPollById.php` и `POST /api/v1/getPollById.php`
- `POST /addPollAnswer.php` и `POST /api/v1/addPollAnswer.php`
- `POST /getPollStatisticsById.php` и `POST /api/v1/getPollStatisticsById.php`
- `POST /likeWebClaim.php` и `POST /api/v1/likeWebClaim.php`
- `POST /dislikeWebClaim.php` и `POST /api/v1/dislikeWebClaim.php`
- `POST /addWebClaim.php` и `POST /api/v1/addWebClaim.php`
- `POST /getWebClaims.php` и `POST /api/v1/getWebClaims.php`
- `POST /getWebClaimTypes.php` и `POST /api/v1/getWebClaimTypes.php`
- `POST /getWebClaimImage.php` и `POST /api/v1/getWebClaimImage.php`
- `POST /addRoadEvent.php` и `POST /api/v1/addRoadEvent.php`
- `POST /getRoadEvents.php` и `POST /api/v1/getRoadEvents.php`
- `POST /getRoadEventTypes.php` и `POST /api/v1/getRoadEventTypes.php`
- `POST /login` и `POST /api/v1/login`
- `POST /logout` и `POST /api/v1/logout`
- `POST /precaptchaRequest.php` и `POST /api/v1/precaptchaRequest.php`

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

#### Эталонные расписания

Под `/api/v1/reference-schedules` доступны CRUD сезонов, вариантов рейсов и
остановок, а также импорт xlsx-файлов (`POST .../import`, `multipart/form-data`).
Времена проверяются по эксплуатационному дню с началом в 03:00. Подробности —
в [backend/README.md](backend/README.md).

## Транспортный портал

Команды контроллера `Api10TransportPortalController` (`ct = 26`). Данные
хранятся в таблицах `vehicle_forecasts`, `station_forecasts`,
`station_schedules`, `station_schedules_full`, `routes`, `route_subroutes`,
`route_points`, `route_stations` и `station_routes`; анимация — в
`vehicle_animations`. Справочники хранятся в `regions`, `stations`, `tags`, а
новости — в `news` с связью `news_tags`. Протокольные команды доступны как по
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

### `POST /getStationSchedulesFull.php`

Полное расписание остановки для маршрута. Обязательные поля `data`: `sid`,
`rtype` (тип маршрута) и `rnum` (номер маршрута); необязательные — `date` и
`rid`. Ответ — объект `{ "type": ..., "points": [...], "intervals": [...] }`,
где `type` принимает значение `byTrips` (отправления) или `byIntervals`
(интервалы). Состав элементов `points`/`intervals` в спецификации не описан,
поэтому они передаются без преобразования. Если сохранённого расписания нет,
возвращается пустое представление `byIntervals`.

### Справочники

```text
POST /getRegions.php   — регионы, обслуживаемые порталом
POST /getStations.php  — остановки (поиск `q`, пагинация `skip`/`take`)
POST /getTags.php      — тэги (фильтр `forEntityTypeId`)
```

Регионы отдаются полями `id`, `name`, `lat`, `lng`, `zoom`. Остановки — `id`,
`name`, `description`, `adress`, `direction`, `lat`, `lng`, `shortname`, `tags`;
имена `adress` и `shortname` сохранены как в ответе портала. Строка `q`
ищется по названию, короткому названию, описанию и адресу с условием
`contains`.

### Новости

```text
POST /getNews.php      — список новостей (поиск `q`, `date`, пагинация)
POST /getNewsById.php  — новость по `data.nid`
```

Новость содержит `id`, `title`, `contentHtml`, `startShowTimeUtc` и `tags`.
`getNewsById.php` возвращает одиночный объект в `data` (не массив); если
новость не найдена — `r = "ok"` с `data = null`.

### `POST /getVehiclesAnimation.php`

Состояние и траектория транспортных средств для анимации движения. Поля
`data`: `curk` (порог номера анимации — в выдачу попадают записи с
`key > curk`), `rids` (идентификаторы маршрутов через запятую), `sort`, `skip`,
`take` (не более 1000).

`data` ответа — объект `{"maxkey": ..., "anims": [...]}`: `maxkey` —
наибольший номер анимации (его клиент передаёт как `curk` в следующем
запросе), `anims` — список состояний. Элементы `anims` повторяют спецификацию:
`key`, `bigJump`, `animPoints`, `gosNum`, `garageNum`, `navTime`, `lat`, `lng`,
`speed`, `dir`, `rid`, `srid`, `rtype`, `rnum`, `stateId`, `lowFloor`, `wifi`,
`flags`, `deviceCode`.

```bash
curl -X POST http://127.0.0.1:8000/getVehiclesAnimation.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 26,
    "cd": "getVehiclesAnimation.php",
    "reg": 86002,
    "data": {"curk": 0, "rids": "1,2", "take": 50}
  }'
```

### `POST /getVehicleInfo.php`

Сведения о транспортном средстве. Команда отсутствует в документации, но
используется клиентом портала для карточки ТС; контракт восстановлен по
клиентскому приложению. Поле `data.deviceCode` (код навигационного устройства —
он же идентификатор ТС на карте) обязательно. Ответ — снимок последнего замера
ТС из `vehicle_animations` (`deviceCode`, `gosNum`, `garageNum`, `rid`, `srid`,
`rtype`, `rnum`, `stateId`, `lowFloor`, `wifi`, `navTime`, `lat`, `lng`, `speed`,
`dir`) и сведения о маршруте `route`, если он есть в справочнике. Если ТС не
найдено, возвращается `r = "ok"` без данных.

### Опросы

```text
POST /getPolls.php              — список опросов (пагинация)
POST /getPollById.php           — опрос с вопросами и вариантами ответа
POST /addPollAnswer.php         — отправка ответов на опрос
POST /getPollStatisticsById.php — статистика прохождения опроса
```

Опрос содержит `id`, `title`, `content` и список вопросов `questions` (`id`,
`text`, `order`, `options: [{id, text, order}]`). Ответы передаются в
`data.answers` массивом `{questionId, optionId}` либо `{questionId,
ownAnswerText}`. Повторный ответ того же `wuid` не сохраняется: `result`
равен `already answered`, а статистика возвращается без изменений. Статистика —
`{totalUsers, answers: [{questionId, statistics: [{optionId, count}]}]}`;
собственные ответы агрегируются под `optionId = 0`. Состав ответов команд
`addPollAnswer.php` и `getPollStatisticsById.php` в документации не описан,
поэтому контракт восстановлен по клиентскому приложению.

### REST-ресурсы транспортного портала

Опубликованы только под `/api/v1` и не требуют `t`/`ct`/`reg`:

| Метод | Путь | Параметры |
| --- | --- | --- |
| `GET` | `/api/v1/vehicle-forecasts` | `deviceCode` (необязательный) |
| `GET` | `/api/v1/station-forecasts` | `sid` (необязательный) |
| `GET` | `/api/v1/station-schedules` | `sid`, `date`, `rid` (обязательные) |
| `GET` | `/api/v1/station-schedules/full` | `sid`, `rtype`, `rnum` (обязательные), `date`, `rid` |
| `GET` | `/api/v1/routes` | `q`, `sort`, `order`, `skip`, `take` |
| `GET` | `/api/v1/routes/geometry` | — (все маршруты с геометрией одним ответом) |
| `GET` | `/api/v1/routes/{route_id}` | `route_id` в пути |
| `GET` | `/api/v1/station-routes` | `sid` (обязательный) |
| `GET` | `/api/v1/vehicles-animation` | `curk`, `rids`, `sort`, `order`, `skip`, `take` |
| `GET` | `/api/v1/vehicles-positions` | `deviceCode`, `rid`, `rnum`, `since`, `until`, `order`, `skip`, `take` |
| `GET` | `/api/v1/regions` | — |
| `GET` | `/api/v1/stations` | `q`, `skip`, `take` |
| `GET` | `/api/v1/tags` | `forEntityTypeId` (необязательный) |
| `GET` | `/api/v1/news` | `q`, `date`, `skip`, `take` |
| `GET` | `/api/v1/news/{news_id}` | `news_id` в пути; 404, если не найдено |
| `GET` | `/api/v1/vehicles/{device_code}` | `device_code` в пути; 404, если не найдено |
| `GET` | `/api/v1/polls` | `skip`, `take` |
| `GET` | `/api/v1/polls/{poll_id}` | `poll_id` в пути; 404, если не найдено |
| `GET` | `/api/v1/polls/{poll_id}/statistics` | `poll_id` в пути |
| `POST` | `/api/v1/polls/{poll_id}/answers` | тело `{wuid, answers}` |
| `POST` | `/api/v1/auth/precaptcha` | — |

```bash
curl 'http://127.0.0.1:8000/api/v1/vehicle-forecasts?deviceCode=A1'
curl 'http://127.0.0.1:8000/api/v1/station-forecasts?sid=10'
curl 'http://127.0.0.1:8000/api/v1/station-schedules?sid=10&date=2026-11-28&rid=5'
curl 'http://127.0.0.1:8000/api/v1/station-schedules/full?sid=10&rtype=bus&rnum=1'
curl 'http://127.0.0.1:8000/api/v1/routes?q=Центр&sort=name&order=asc&take=50'
curl 'http://127.0.0.1:8000/api/v1/routes/geometry'
curl 'http://127.0.0.1:8000/api/v1/routes/1'
curl 'http://127.0.0.1:8000/api/v1/station-routes?sid=10'
curl 'http://127.0.0.1:8000/api/v1/vehicles-animation?rids=1,2&sort=speed&order=desc&take=50'
curl 'http://127.0.0.1:8000/api/v1/vehicles-positions?rid=1&since=2026-11-28T00:00:00&take=100'
curl 'http://127.0.0.1:8000/api/v1/stations?q=Вокзал&take=20'
curl 'http://127.0.0.1:8000/api/v1/tags?forEntityTypeId=63'
curl 'http://127.0.0.1:8000/api/v1/news?take=20'
curl 'http://127.0.0.1:8000/api/v1/vehicles/D100'
curl 'http://127.0.0.1:8000/api/v1/polls'
curl 'http://127.0.0.1:8000/api/v1/polls/1/statistics'
curl -X POST 'http://127.0.0.1:8000/api/v1/polls/1/answers' \
  -H 'Content-Type: application/json' \
  -d '{"wuid": 1, "answers": [{"questionId": 1, "optionId": 2}]}'
```

`GET /api/v1/vehicles-animation` повторяет форму протокольного ответа —
объект `{"maxkey": ..., "anims": [...]}`.

`GET /api/v1/vehicles-positions` возвращает историю GPS-меток (по умолчанию —
от новых к старым). Это собственный ресурс сервиса: данные собирает фоновый
коллектор, поэтому `t`/`ct`/`reg` не нужны.

## Авторизация

Контроллер авторизации имеет номер `ct = 0`, доступен всегда и не требует
настройки на сервере. Команды не используют общий `ControllerAuthorizer`:
`login` проверяет только `ct`, а `logout` принимает любой токен.

Пользователи хранятся в `web_users` (пароль — хеш `pbkdf2_sha256`), активные
сессии — в `web_user_sessions`. Демо-пользователь `demo` / `demo` (описание
«Демонстрационный пользователь») создаётся командой `seed-demo`.

### `POST /login`

Проверяет `data.user` и `data.pass` и возвращает токен сессии. Поля `t` и
`reg` структурно обязательны, но не проверяются. При неверных кредах
возвращается HTTP 200 с `r = "fail"`, `reason = "invalid_credentials"`.

```bash
curl -X POST http://127.0.0.1:8000/login \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 0,
    "cd": "login",
    "reg": 86002,
    "data": {"user": "demo", "pass": "demo"}
  }'
```

Ответ: `data` содержит `token`, `userId` (строка) и `userDescription`.

### `POST /logout`

Удаляет сессию по переданному токену `t`. Команда идемпотентна: если сессии
нет, всё равно возвращается `r = "ok"`.

```bash
curl -X POST http://127.0.0.1:8000/logout \
  -H "Content-Type: application/json" \
  -d '{
    "t": "<токен из login>",
    "ct": 0,
    "cd": "logout",
    "reg": 86002
  }'
```

### REST-авторизация

Для доверенных клиентов без конверта команды доступны:

```text
POST /api/v1/auth/login   — тело {"user": "demo", "pass": "demo"}
POST /api/v1/auth/logout  — тело {"token": "<токен>"}
```

`POST /api/v1/auth/login` возвращает объект `{token, userId, userDescription}`
напрямую (без оболочки `r`); при неверных кредах — HTTP 401 с
`detail = "Неверный логин или пароль."`. `POST /api/v1/auth/logout` всегда
возвращает `204 No Content` и идемпотентен.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"user": "demo", "pass": "demo"}'
```

### `POST /precaptchaRequest.php`

Подготовительный запрос к капче при входе. Команда доступна без `t`/`ct`/`reg`:
клиент передаёт только название команды и необязательный токен капчи `tk`. На
данном сервере капча не настроена, поэтому возвращается `r = "ok"`,
`reason = "precaptcha success"` и `data = {"precaptcha": true}`.

```bash
curl -X POST http://127.0.0.1:8000/precaptchaRequest.php \
  -H "Content-Type: application/json" \
  -d '{"cd": "precaptchaRequest.php", "tk": ""}'
```

REST-аналог — `POST /api/v1/auth/precaptcha` (возвращает `{"precaptcha": true}`).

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

REST-аналоги (только `/api/v1`):

```text
GET  /api/v1/web-claims?wuid=1
POST /api/v1/web-claims
GET  /api/v1/web-claim-images/{image_id}
POST /api/v1/web-claims/{web_claim_id}/like?wuid=1
POST /api/v1/web-claims/{web_claim_id}/dislike?wuid=1
GET  /api/v1/web-claim-types
```

`GET /api/v1/web-claims` принимает `wuid` (обязательный, определяет поле
`like`), а также необязательные `q` и `date`. `POST /api/v1/web-claims`
принимает обращение в формате `multipart/form-data` (поля `title`, `content`,
`contact_email`, `wuid`, `type_id`, `lat`, `lng` и файлы `images`) и
возвращает созданную запись с HTTP 201. `GET /api/v1/web-claim-images/{image_id}`
отдаёт бинарное содержимое картинки (HTTP 404, если её нет).

`GET /api/v1/web-claim-types` — REST-вариант команды `getWebClaimTypes.php`,
которая обслуживается общим контроллером (`ct = 23`) и возвращает
справочник типов обращений (`id`, `name`).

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

## Обращения и дорожные события

Обращения хранятся в `web_claims`, их типы и статусы — в `web_claim_types` и
`web_claim_statuses`, картинки — в `web_claim_images`. Команды обслуживаются
общим контроллером (`ct = 23`).

### `POST /addWebClaim.php`

Добавляет обращение вместе с картинками. Запрос передаётся в формате
`multipart/form-data`: параметры команды и поля обращения — обычные части
формы (`data.title`, `data.content`, `data.contactEmail`, `data.wuid`,
`data.typeId`, `data.lat`, `data.lng`), файлы — в поле `data.images`.
`data.title`, `data.wuid`, `data.typeId`, `data.lat`, `data.lng`
обязательны. Ответ: `{ "r": "ok", "data": <id обращения> }`.

```bash
curl -X POST http://127.0.0.1:8000/addWebClaim.php \
  -F t=11111111-50b3-4fec-b922-8a50a1d38366 \
  -F ct=23 \
  -F cd=addWebClaim.php \
  -F reg=86002 \
  -F data.title="Яма на дороге" \
  -F data.content="Огромная яма на перекрёстке" \
  -F data.wuid=1 \
  -F data.typeId=1 \
  -F data.lat=61.00417 \
  -F data.lng=69.00194 \
  -F data.images=@photo.png
```

### `POST /getWebClaims.php`

Список обращений. `wuid` обязателен и определяет значение поля `like`;
`q` ищет подстроку в заголовке и содержании, `date` (`YYYY-MM-DD`)
ограничивает выдачу одним днём (UTC).

```bash
curl -X POST http://127.0.0.1:8000/getWebClaims.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 23,
    "cd": "getWebClaims.php",
    "reg": 86002,
    "data": {"wuid": 1, "q": "яма", "date": "2026-11-28"}
  }'
```

Элементы `data` содержат `id`, `title`, `content`, `creationTimeUtc`,
`response`, `lat`, `lng`, вложенные `type` и `status`, `like`, `totalLikes`,
`totalDislikes`, `imageIds`.

### `POST /getWebClaimImage.php`

Возвращает бинарное содержимое картинки (`image/*`) по `data.imageId*`.
При ошибке авторизации возвращается JSON-конверт с `r`, при отсутствии
картинки — HTTP 404.

```bash
curl -X POST http://127.0.0.1:8000/getWebClaimImage.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 23,
    "cd": "getWebClaimImage.php",
    "reg": 86002,
    "data": {"imageId": 1}
  }' --output image.png
```

### `POST /addRoadEvent.php`

Добавляет дорожное событие (таблица `road_events`). Обязательные поля —
`data.title`, `data.typeId`, `data.lat`, `data.lng`, `data.webUserId`. Ответ:
`{ "r": "ok", "data": <id события> }`.

```bash
curl -X POST http://127.0.0.1:8000/addRoadEvent.php \
  -H "Content-Type: application/json" \
  -d '{
    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
    "ct": 23,
    "cd": "addRoadEvent.php",
    "reg": 86002,
    "data": {
      "title": "Дорожные работы",
      "typeId": 1,
      "lat": 61.00417,
      "lng": 69.00194,
      "webUserId": 1
    }
  }'
```

### `POST /getRoadEvents.php` и `POST /getRoadEventTypes.php`

`getRoadEvents.php` возвращает список событий (новые — первыми); элемент `data`
содержит `id`, `title`, `creationTimeUtc`, `lat`, `lng` и вложенные `type`
(`id`, `name`, `iconName`) и `status` (`id`, `name`, `isDefault`, `isHidden`).
`getRoadEventTypes.php` отдаёт справочник типов с иконками. Обе команды
обслуживаются общим контроллером (`ct = 23`).

```text
GET  /api/v1/road-events       — REST-вариант getRoadEvents.php
POST /api/v1/road-events       — REST-вариант addRoadEvent.php
GET  /api/v1/road-event-types  — REST-вариант getRoadEventTypes.php
```

`POST /api/v1/road-events` принимает событие в теле JSON (`title`, `typeId`,
`lat`, `lng`, `webUserId`) и возвращает созданную запись с HTTP 201.

## Разделы Swagger

В Swagger UI протокольные команды (пути как в спецификации, например
`/likeWebClaim.php`) и собственные REST-ресурсы (`/api/v1/...`) разнесены по
разным категориям:

- `Protocol: System windows`, `Protocol: Address`, `Protocol: Transport portal`,
  `Protocol: Reference data`, `Protocol: News`, `Protocol: Polls`,
  `Protocol: Authorization`, `Protocol: Web claims`, `Protocol: Road events` —
  команды протокола;
- `REST API: System windows`, `REST API: Address`, `REST API: Transport portal`,
  `REST API: Reference data`, `REST API: News`, `REST API: Polls`,
  `REST API: Web claims`, `REST API: Road events`, `REST API: Authorization`,
  `REST API: Analytics` — REST-ресурсы.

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
- обращения: добавление с картинками и без, список с фильтрами по `q` и `date`,
  подсчёт `like`/`totalLikes`/`totalDislikes`, выдача картинки и 404, REST-список,
  REST-создание и REST-выдача картинки;
- дорожные события: создание (включая REST), разграничение записей, валидация и
  авторизация;
- чтение дорожных событий: вложенные `type`/`status`, справочник типов и REST;
- справочники: регионы, остановки с поиском и пагинацией, тэги с фильтром;
- новости: упорядочивание по дате, поиск `q`, фильтр `date`, новость по `id`,
  REST-список, REST-элемент и 404;
- полное расписание остановки: `byTrips`, дефолт `byIntervals` и REST;
- типы обращений: протокольная команда и REST-справочник;
- авторизация: успешный вход, неверные креды, создание/удаление сессии,
  идемпотентный `logout`, `ct = 0`, версионированные пути, REST `login`/`logout`;
- анимация транспорта: список, `curk`, `rids`, сортировка, пагинация,
  авторизация `ct = 26`, REST-вариант (`maxkey`/`anims`, `garageNum`) и теги
  Swagger;
- сбор GPS: запись анимаций и истории, идемпотентность по `device_code` +
  `nav_time`, пакетные запросы `rids`, очистка устаревших анимаций и
  REST-фильтры истории;
- статистика движения: определение прибытий по геозонам, медианный интервал,
  отклонения и статусы, фильтры типа дня и части дня, сопоставление остановок
  со справочником, пустой отчёт, детализация `trips` и теги Swagger;
- сведения о ТС: последний замер по `deviceCode`, вложенный маршрут, пустой
  результат, 422 без `deviceCode` и REST с 404;
- опросы: список, вопросы и варианты ответа `order`, отправка ответов,
  повторный ответ `already answered`, статистика `totalUsers` и REST-варианты с
  404;
- капча: `precaptchaRequest.php` без `t`/`ct`/`reg` и REST-вариант;
- разделение протокольных команд и REST-ресурсов по тегам Swagger;
- проверка токена, номера контроллера и региона;
- валидация тел запросов (422);
- фильтрация, сортировка, пагинация, `totalCount`;
- выбор ближайшего адреса, пустой результат, границы координат;
- геоутилиты (haversine, bounding box, антимеридиан);
- health-check и наличие эндпоинтов в OpenAPI.

## Миграции

```bash
python -m alembic upgrade head
python -m alembic revision --autogenerate -m "add table"
python -m alembic check
python -m alembic downgrade -1
```

`python -m alembic` работает и там, где консольный скрипт `alembic` не
установлен в активное окружение. Команды можно запускать из любого каталога:
`script_location` и `prepend_sys_path` в `alembic.ini` заданы относительно
самого файла (`%(here)s`), а URL SQLite — относительно `backend/`.

Для SQLite включена проверка внешних ключей (`PRAGMA foreign_keys=ON` на
каждом соединении): без неё `ON DELETE CASCADE` игнорировался бы и после
удаления родительской записи оставались бы осиротевшие строки.

`make db-check` показывает текущую ревизию и проверяет, что модели и
миграции согласованы. Если база была отмечена удалённой пустой ревизией,
выставьте актуальную вручную: `python -m alembic stamp 20261128_0008`.

Первичная миграция создаёт таблицы `system_windows` и `address_points` с
индексами, миграция `20261128_0002` — таблицы `vehicle_forecasts`,
`station_forecasts` и `station_schedules`, миграция `20261128_0003` —
таблицы маршрутов `routes`, `route_subroutes`, `route_points`,
`route_stations` и `station_routes`, миграция `20261128_0004` — таблицу
оценок обращений `web_claim_votes` с уникальным ограничением по паре
(`wuid`, `web_claim_id`), миграция `20261128_0005` — таблицы обращений
`web_claims`, их типов и статусов, картинок и дорожных событий, а миграция
`20261128_0006` — таблицы пользователей `web_users`, их сессий
`web_user_sessions` и анимаций `vehicle_animations`, а миграция
`20261128_0007` — таблицы справочников (`regions`, `tags`, `stations`), новостей
(`news`, `news_tags`), типов и статусов дорожных событий
(`road_event_types`, `road_event_statuses`), полных расписаний
(`station_schedules_full`), а также колонки `road_events.status_id` и
`vehicle_animations.garage_num`, а миграция `20261128_0008` — таблицы опросов
(`polls`, `poll_questions`, `poll_options`, `poll_answers`), миграция
`20261128_0009` — историю GPS-наблюдений `vehicle_positions`, а
`20261128_0010` приводит внешние ключи к типу первичных ключей
(`BigInteger`). Модели используют `BigInteger` на PostgreSQL и `Integer` на
SQLite, поэтому автоинкремент корректно работает в обеих СУБД.

## Docker и развёртывание

Весь проект собирается в **один контейнер**: nginx (статика фронтенда, TLS и
прокси) + uvicorn (API) + приложение. nginx и uvicorn общаются через
unix-сокет `/run/surbus/api.sock`, локальный TCP внутри контейнера не
используется. PostgreSQL остаётся отдельным контейнером на том же хосте и
доступен приложению по TCP.

### Как устроен образ

| Этап | Что делает |
| --- | --- |
| `frontend` (`node:22-slim`) | `npm ci && npm run build` → `/srv/static` |
| `runtime` (`python:3.12-slim`) | `pip install .`, nginx, supervisor; статика из предыдущего этапа |

`deploy/entrypoint.sh` подставляет домен в шаблон nginx, применяет миграции
Alembic (`SURBUS_RUN_MIGRATIONS=1`), проверяет конфигурацию (`nginx -t`) и
запускает `supervisord` (процессы `api` и `nginx`).

### Переменные

Файл `.env` в корне (см. `.env.example`):

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `SURBUS_DOMAIN` | `surbus.space` | Домен без `www`; канонический хост — `www.<домен>` |
| `SURBUS_CERT_NAME` | `www.surbus.space` | Каталог в `/etc/letsencrypt/live` (по первому `-d` у certbot) |
| `SURBUS_DATABASE_URL` | `postgresql+psycopg://…@157.228.145.177:5432/surbus` | Подключение к PostgreSQL |
| `SURBUS_WORKERS` | `2` | Число воркеров uvicorn |
| `SURBUS_RUN_MIGRATIONS` | `1` | Применять миграции при старте |
| `SURBUS_ALLOW_HTTP_ONLY` | `0` | `1` — запуск без TLS для выпуска сертификата |

Остальные параметры приложения (`SURBUS_PORTAL__*`, `SURBUS_COLLECTOR__*`,
`SURBUS_ANALYTICS__*`) описаны в разделе «Конфигурация» и в
`backend/.env.example`; их можно добавить в тот же `.env`.

### Запуск

```bash
cp .env.example .env          # проверьте SURBUS_DATABASE_URL и домен
docker compose up -d --build
docker compose logs -f
```

Наполнение данными портала и запуск сбора GPS — внутри контейнера:

```bash
docker compose exec app python -m app.cli sync-portal --what all
docker compose exec app python -m app.cli collect --once
```

### nginx и домен

Контейнер монтирует `/etc/letsencrypt` с хоста; нужны только сам сертификат и
ключ. `options-ssl-nginx.conf` и `ssl-dhparams.pem` не требуются — TLS-настройки
вшиты в образ (`deploy/nginx/snippets/ssl-params.conf`). Для `surbus.space`
нужен сертификат с SAN на apex и `www` (выпускается до первого запуска, пока
порт 80 свободен):

```bash
sudo certbot certonly --standalone -d surbus.space -d www.surbus.space
```

Каталог `live/…` certbot называет по первому `-d`, поэтому он может быть
`www.surbus.space` (по умолчанию) или `surbus.space` — задаётся переменной
`SURBUS_CERT_NAME`; при пустом значении точка входа сама проверяет оба варианта.

Маршрутизация (`deploy/nginx/templates/https.conf.template`):

| Запрос | Обслуживание |
| --- | --- |
| неизвестный Host/SNI | `444` (соединение закрывается) |
| HTTP `surbus.space` / `www` | `301` → `https://www.surbus.space/…` |
| `https://surbus.space` | `301` → `https://www.surbus.space/…` |
| `https://www.surbus.space/` | статика из `/srv/static`, SPA-fallback на `index.html` |
| `/api/` | прокси на unix-сокет API |
| `/*.php`, `/loadSystemWindows`, `/getAddressByPosition`, `/login`, `/logout` | прокси на API (протокольные команды без префикса) |
| `/health`, `/openapi.json`, `/docs`, `/redoc` | прокси на API |
| `/assets/` | хэшированные ассеты, кэш на год |
| `/map-tiles/` | локальные тайлы; отсутствующие — из OSM с кэшем |

Продление сертификата и перезагрузка nginx:

```bash
sudo certbot renew --quiet
docker compose exec app nginx -s reload
```

### Тайлы карты

`cd frontend && npm run tiles:download` скачивает тайлы в
`frontend/public/map-tiles`; compose монтирует каталог в
`/srv/static/map-tiles:ro`. Если тайла нет, nginx проксирует его на
OpenStreetMap и кэширует в томе `nginx_cache`.

### Примечания

- При `SURBUS_COLLECTOR__ENABLED=true` или
  `SURBUS_COLLECTOR__FORECAST_ENABLED=true` используйте `SURBUS_WORKERS=1` или
  запускайте сборщики отдельными процессами (`python -m app.cli collect`,
  `python -m app.cli sync-portal --what forecasts`), иначе каждый воркер
  будет опрашивать портал.
- `docker compose exec app nginx -s reload` перечитывает конфиг после смены
  сертификатов; статику обновляет пересборка образа.
- Подробности по каталогу `deploy` — в [deploy/README.md](deploy/README.md).

## Принятые проектные решения

- **Серверная сторона протокола.** Приложение принимает команды и валидирует
  `t`/`ct`/`reg` по конфигурации контроллера; внешние геокодеры не вызываются.
- **Данные в БД.** Окна хранятся в `system_windows`, адреса — в
  `address_points`. Таблицу адресов можно наполнить импортом или
  `seed-demo`.
- **Данные транспортного портала.** Прогнозы и расписания хранятся в
  `vehicle_forecasts`, `station_forecasts`, `station_schedules` и
  `station_schedules_full`, маршруты — в `routes` с подмаршрутами, точками и
  остановками; справочники — в `regions`, `stations`, `tags`, а новости — в
  `news`. Поле `time` расписания хранится строкой (`HH:MM`), поскольку состав
  вложенного объекта в спецификации не описан. `vehicleTagIds`, `tags` и
  `payload` полного расписания хранятся в JSON-колонках.
- **Сбор статистики.** Текущее состояние транспорта и история GPS разделены:
  `vehicle_animations` — последний срез (append/upsert по `key`),
  `vehicle_positions` — неизменяемый временной ряд. Уникальность
  (`device_code`, `nav_time`) делает сбор идемпотентным, а удаление старых
  анимаций сохраняет монотонность `maxkey`: курсор `curk` у клиента не
  сбрасывается.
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
- **Обращения и дорожные события.** Обращения, их типы/статусы и картинки
  хранятся в отдельных таблицах; `addWebClaim.php` принимает
  `multipart/form-data`, как указано в спецификации, а картинки сохраняются в
  `web_claim_images` (BLOB) и отдаются `getWebClaimImage.php` как `image/*`.
  `getWebClaims.php` не фильтрует по `wuid`: параметр нужен, чтобы вычислить
  персональное поле `like`. Для `addRoadEvent.php` в спецификации перечислены
  только поля события, поэтому они принимаются в объекте `data` — так же, как
  у остальных команд протокола.
- **Авторизация.** Контроллер `ct = 0` доступен всегда, поэтому `login` не
  проверяет `t`/`reg` (только `ct`), а `logout` идемпотентен. Пароли хранятся
  как хеш `pbkdf2_sha256` (только stdlib), сессии — в `web_user_sessions`;
  токен выдаётся `secrets.token_urlsafe` и не истекает автоматически.
  `userId` отдаётся строкой, как в спецификации. Выданные токены пока не
  проверяют остальные команды: они по-прежнему сверяют статический токен
  контроллера из конфигурации. REST-варианты `POST /api/v1/auth/login`
  (401 при ошибке) и `POST /api/v1/auth/logout` (204) публикуются для
  доверенных клиентов.
- **Анимация транспорта.** Записи хранятся в `vehicle_animations`; ключ `key`
  назначает источник данных, поэтому автоинкремент отключён, а траектория
  `animPoints` хранится JSON-массивом, как и прочие вложенные структуры.
  Протокольный и REST-ответы имеют единую форму — объект
  `{"maxkey": ..., "anims": [...]}` — чтобы клиент мог переиспользовать
  `maxkey` как `curk` в следующем запросе. Поле `garageNum` добавлено отдельной
  колонкой `garage_num`. REST-вариант использует белый список полей
  сортировки и `take ≤ 1000`, как и остальные команды портала.
- **Справочники и новости.** `getRegions.php`, `getStations.php`, `getTags.php`,
  `getNews.php` и `getNewsById.php` обслуживаются контроллером транспортного
  портала (`ct = 26`). Названия `adress` и `shortname` сохранены в ответах как
  в спецификации (в моделях — `address`/`short_name`). Новость хранит тэги
  через связь M2M (`news_tags`). `getNewsById.php` возвращает одиночный объект
  (не массив), а REST-элемент отдаёт 404, если новости нет.
- **Полное расписание.** `getStationSchedulesFull.php` хранит полезную нагрузку
  в `station_schedules_full` JSON-колонкой, поскольку состав `points` и
  `intervals` в спецификации не описан; отсутствие записи даёт пустое
  представление `byIntervals`.
- **Чтение дорожных событий.** `getRoadEvents.php` и `getRoadEventTypes.php`
  добавлены вместе с таблицами-справочниками `road_event_types` и
  `road_event_statuses`. Вложенные `type`/`status` объявлены в модели как
  `viewonly`-связи по совпадению идентификаторов: тип и статус задаются
  числами из ответов портала и не связаны внешними ключами.
- **Токен в REST-эндпоинтах.** Клиент не передаёт `t`/`ct`/`reg`: сервер сам
  использует настроенного контроллера. Это уместно для доверенных
  first-party клиентов; внешняя аутентификация остаётся задачей deployment-слоя.
- **Опросы.** Хранятся в `polls`, `poll_questions`, `poll_options` и
  `poll_answers`. Колонка порядка называется `ord` (в ответе — `order`), чтобы
  не конфликтовать с зарезервированным словом SQL. Состав ответов
  `addPollAnswer.php` и `getPollStatisticsById.php` в документации не описан,
  поэтому контракт восстановлен по клиенту: ответы — массив
  `{questionId, optionId|ownAnswerText}`, повторный ответ по `wuid` даёт
  `already answered`, собственные ответы агрегируются в статистике под
  `optionId = 0`.
- **Сведения о ТС.** Команда `getVehicleInfo.php` отсутствует в документации;
  её контракт восстановлен по клиенту. В качестве источника используется
  последняя по `key` запись `vehicle_animations` для `deviceCode` плюс
  справочник `routes`; отсутствие ТС даёт `r = "ok"` без данных, а REST — 404.
  Бренд/модель в локальной БД не хранятся, поэтому в ответе их нет.
- **Капча.** `precaptchaRequest.php` работает без `t`/`ct`/`reg`: клиент
  передаёт только `cd` и `tk`. На сервере капча не настроена, поэтому, как и
  реальный портал, команда возвращает `precaptcha = true`.
- **Осознанно не реализовано.** `buildRoute.php` — построение маршрута требует
  графа дорог и внешнего роутинга; `getVirtualDisplayFrames.php` — кадры
  виртуального табло (презентационный слой, состав не описан);
  `translation.json` — статический ресурс локализации, а не команда протокола.
  Справочники, новости и опросы из этого списка реализованы.
- **`filter`/`sort`.** Реализован безопасный белый список полей и операторов;
  условия объединяются через `AND`.

## Разработка

Backend:

```bash
cd backend
make format   # ruff format + ruff --fix
make lint     # ruff + mypy
make test     # pytest
make run      # uvicorn с --reload
```

Frontend:

```bash
cd frontend
npm run lint
npm run format:check
npm run build
```

Проверка и пересборка контейнера:

```bash
docker compose build
docker compose up -d
```
