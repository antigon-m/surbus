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
