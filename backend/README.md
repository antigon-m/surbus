# Surbus backend

FastAPI-сервис Surbus. Подробная документация — в [корневом README](../README.md).

## Быстрый старт

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
python -m alembic upgrade head
python -m app.cli seed-demo   # необязательно: демонстрационные данные
uvicorn app.main:app --reload
```

Swagger UI: <http://127.0.0.1:8000/docs>, ReDoc: <http://127.0.0.1:8000/redoc>.

## Проверки

```bash
make test
make lint
```

## Миграции

```bash
python -m alembic upgrade head
python -m alembic revision --autogenerate -m "describe change"
python -m alembic check   # убедиться, что модели и миграции согласованы
```

Относительный путь SQLite (`sqlite+aiosqlite:///./surbus.db`) разрешается от
каталога `backend`, а не от текущего каталога, поэтому база не зависит от
того, откуда запущены приложение и миграции. Для SQLite включена проверка
внешних ключей (`PRAGMA foreign_keys=ON`).

## Наполнение данными из портала

Локальная БД по умолчанию пуста, а команды читают только её. Утилита
`sync-portal` загружает реальные данные
[портала Сургута](https://bus.admsurgut.ru) теми же командами Api10, которые
обслуживает приложение, и идемпотентно пишет их в БД (повторный запуск
обновляет записи по идентификатору).

```bash
python -m app.cli sync-portal --what reference   # регионы, остановки, маршруты, связи
python -m app.cli sync-portal --what news        # новости и тэги
python -m app.cli sync-portal --what animation   # текущая анимация движения ТС
python -m app.cli sync-portal --what all         # всё перечисленное
```

Параметры источника (`--base-url`, `--ct`, `--reg`, `--token`) и флаги
(`--skip-station-routes`, `--station-limit`, `--rids`, `--batch-size`,
`--no-prune`, `--tag-entity-type`) описаны в корневом README и в
`python -m app.cli sync-portal --help`.

Анимация обновляется постоянно: для актуальной картины запускайте
`--what animation` по расписанию (например, раз в минуту). Полная
синхронизация связей остановка→маршрут делает ≈457 запросов и нужна
редко.

## Постоянный сбор GPS

Для статистики текущей анимации недостаточно: коллектор опрашивает портал и
складывает историю в `vehicle_positions` (уникальность `device_code` +
`nav_time`), а текущее состояние обновляет в `vehicle_animations`.

```bash
python -m app.cli collect --once   # один такт
python -m app.cli collect          # цикл, интервал из настроек
```

Фоновый сбор при старте приложения включается переменной
`SURBUS_COLLECTOR__ENABLED=true`, интервал — `SURBUS_COLLECTOR__INTERVAL_S`.
Историю отдаёт `GET /api/v1/vehicles-positions`. Подробнее — в корневом
README.

Если PostgreSQL доступен только через туннель (VPN перекрывает прямой TCP),
запускайте те же команды через обёртку:

```bash
python -m scripts.tunneled --bind-device wlan0 --bind-address 10.42.0.190 \
    -- python -m app.cli collect --once
```

или используйте цели Makefile `collect-once-tunneled`, `collect-tunneled`,
`run-tunneled` с переменными `BIND_DEVICE`/`BIND_ADDRESS`.

## Импорт эталонных расписаний

Эталонное расписание хранится в `schedule_variants` (маршрут, время
отправления, сезон и флаги дней) и `reference_schedules` (остановка, время).
`seasons` задаёт период действия. `Trip` и `TripVariant` оставлены в схеме для
обратной совместимости, но новый импорт их не использует.

Импорт выполняется через `POST /api/v1/reference-schedules/import`
(`multipart/form-data`). Параметры формы: `season`, `season_start`,
`season_end`, `days` (`labor,saturday,sunday`), `route`, `dry_run`, `strict`,
`station_map` (JSON-карта «название в файле → station_id») и `files` — один
или несколько `.xlsx`.

Парсер не привязан к координатам: он ищет таблицы по парам «время —
остановка», поэтому мусор сверху, сдвиг таблицы, несколько таблиц на листе и
объединённые ячейки не мешают. Время в xlsx читается и как `time`, и как
текст (`05:50`, `5:50`, `05:50:00`, `6:42*`). Время `25:10` — ошибка.

Импорт ничего не удаляет и не ведёт таблицу файлов: он находит или создаёт
`ScheduleVariant` по маршруту, времени, сезону и флагам, затем добавляет
недостающие строки `ReferenceSchedule`. Существующие строки пропускаются,
поэтому повторная загрузка и ручные правки не затираются.

Начало эксплуатационного дня — 03:00: времена 00:00–02:59 при сортировке
считаются поздним вечером предыдущего дня.

## REST API эталонных расписаний

Редактирование доступно под `/api/v1/reference-schedules`. Учётные данные
контроллера не требуются.

| Метод | Путь | Назначение |
| --- | --- | --- |
| GET | `/seasons` | список сезонов |
| POST | `/seasons` | создать сезон |
| GET/PATCH/DELETE | `/seasons/{season_id}` | сезон |
| GET | `/variants` | варианты с фильтрами `routeId`, `seasonId`, `labor`, `saturday`, `sundayHoliday` |
| POST | `/variants` | создать вариант |
| GET/PATCH/DELETE | `/variants/{variant_id}` | вариант (GET — с остановками) |
| GET/PUT | `/variants/{variant_id}/stops` | получить/полностью заменить остановки |
| POST | `/variants/{variant_id}/stops` | добавить остановку |
| DELETE | `/variants/{variant_id}/stops/{station_id}?time=HH:MM` | удалить остановку |
| POST | `/import` | загрузить xlsx (`multipart/form-data`) |

Времена в JSON — `HH:MM` или `HH:MM:SS`; `25:10` отклоняется. Порядок остановок
считается по эксплуатационному дню с началом в 03:00. `PUT /stops` принимает
полный набор и сам сортирует его; дубликаты и убывающие времена отклоняются.

Импорт принимает поля формы `season`, `season_start`, `season_end`, `days`,
`route`, `dry_run`, `strict`, `station_map` (JSON) и файлы `files`.
## Развёртывание

Весь проект (фронтенд + backend + nginx) собирается в один Docker-образ
корневым `Dockerfile`; nginx и API общаются по unix-сокету. Пошаговая
инструкция — в корневом README (раздел «Docker и развёртывание») и в
[deploy/README.md](../deploy/README.md). Цели Makefile `docker-up` /
`docker-down` работают с корневым `docker-compose.yml`.
