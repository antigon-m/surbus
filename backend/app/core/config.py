"""Конфигурация приложения.

Все значения можно переопределить переменными окружения с префиксом
``SURBUS_`` (например, ``SURBUS_DATABASE_URL``). Для вложенных параметров
используется разделитель из двух подчёркиваний (например,
``SURBUS_CONTROLLER__T``).
"""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Каталог ``backend`` (родитель ``app``): от него отсчитываются относительный
# путь SQLite и файл ``.env``, чтобы результат не зависел от текущего каталога
# процесса. ``parents[0]`` — ``core``, ``parents[1]`` — ``app``.
# Пакет может быть установлен вне дерева проекта (``pip install .`` в образе):
# тогда каталога ``backend`` рядом с кодом нет и опираемся на текущий каталог,
# где лежат ``alembic.ini`` и база.
_package_dir = Path(__file__).resolve().parents[2]
BACKEND_DIR = _package_dir if (_package_dir / "alembic.ini").is_file() else Path.cwd()


def _absolutize_sqlite_url(url: str) -> str:
    """Сделать относительный путь SQLite-базы абсолютным от ``backend/``.

    В ``sqlite+aiosqlite:///./surbus.db`` путь привязан к текущему каталогу
    процесса: запуск приложения и Alembic из разных каталогов приводил бы к
    разным файлам, в том числе к пустой базе без таблиц. Фиксируем путь
    относительно каталога ``backend``.
    """

    if not url.startswith("sqlite"):
        return url

    scheme, separator, path = url.partition(":///")
    if not separator or not path:
        return url
    if path == ":memory:" or path.startswith("file:"):
        return url

    candidate = Path(path)
    if candidate.is_absolute():
        return url

    resolved = (BACKEND_DIR / candidate).resolve()
    return f"{scheme}{separator}{resolved}"


class ControllerSettings(BaseModel):
    """Описание контроллера, которому разрешено вызывать API команд.

    Значения повторяют серверный элемент ``<controller .../>`` конфигурации
    транспортной платформы. Каждый запрос команды должен передавать те же
    ``ct`` (номер контроллера), ``reg`` (идентификатор региона) и ``t``
    (токен), чтобы приложение могло отклонять запросы, выданные не для этого
    контроллера. Приложение обслуживает общий контроллер и контроллер
    транспортного портала.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    type: Literal[
        "Api10CommonController",
        "Api10TransportPortalController",
    ] = "Api10CommonController"
    id: int = 23
    reg: int = 86002
    t: str = "11111111-50b3-4fec-b922-8a50a1d38366"


class PortalSettings(BaseModel):
    """Параметры источника данных — транспортного портала.

    Портал (``bus.admsurgut.ru``) принимает те же команды Api10, что и это
    приложение, по адресу ``/php/apiRequest.php?<команда>``. Значения по
    умолчанию повторяют ``localConfig.js`` портала: токен там публичный,
    поэтому чтение справочников доступно без авторизации. Настройки читаются
    из переменных ``SURBUS_PORTAL__*``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    base_url: str = "https://bus.admsurgut.ru/php/apiRequest.php"
    ct: int = 26
    reg: int = 86002
    t: str = "11111111-50b3-4fec-b922-8a50a1d38366"
    timeout_s: float = Field(default=30.0, gt=0, le=300)
    connect_timeout_s: float = Field(
        default=10.0,
        gt=0,
        le=60,
        description=(
            "Тайм-аут установки соединения с порталом. Отдельный от ``timeout_s``, "
            "чтобы недоступный портал не растягивал цикл сбора на минуты."
        ),
    )
    animation_batch: int = Field(
        default=100,
        ge=1,
        le=500,
        description="Сколько id маршрутов передавать за один запрос анимации.",
    )


class CollectorSettings(BaseModel):
    """Параметры фонового сбора GPS-наблюдений транспорта.

    Коллектор периодически опрашивает портал командой
    ``getVehiclesAnimation.php``, обновляет текущее состояние транспорта и
    складывает историю GPS-меток в таблицу ``vehicle_positions``. Настройки
    читаются из переменных ``SURBUS_COLLECTOR__*``.

    ``animation_retention_minutes`` ограничивает размер таблицы текущих
    анимаций: старые записи удаляются, поэтому ``maxkey`` остаётся монотонным
    и клиенты не сбрасывают курсор. ``positions_retention_days`` ограничивает
    глубину истории; ``0`` отключает очистку.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = Field(
        default=False,
        description="Запускать фоновый сбор при старте приложения.",
    )
    interval_s: float = Field(
        default=30.0,
        ge=5.0,
        le=3600.0,
        description="Пауза между опросами портала, секунды.",
    )
    route_batch: int = Field(
        default=100,
        ge=1,
        le=500,
        description="Сколько id маршрутов передавать за один запрос анимации.",
    )
    store_history: bool = Field(
        default=True,
        description="Сохранять историю GPS-меток в ``vehicle_positions``.",
    )
    animation_retention_minutes: int = Field(
        default=30,
        ge=0,
        le=10_080,
        description="Сколько минут хранить текущие анимации (0 — не удалять).",
    )
    positions_retention_days: int = Field(
        default=0,
        ge=0,
        le=3650,
        description="Сколько дней хранить историю GPS (0 — хранить всё).",
    )
    forecast_enabled: bool = Field(
        default=False,
        description=(
            "Запускать фоновое обновление прогнозов прибытия при старте приложения "
            "(наполняет ``station_forecasts`` и ``vehicle_forecasts``)."
        ),
    )
    forecast_interval_s: float = Field(
        default=600.0,
        ge=60.0,
        le=3600.0,
        description="Пауза между обновлениями прогнозов, секунды.",
    )
    forecast_concurrency: int = Field(
        default=4,
        ge=1,
        le=32,
        description="Сколько запросов прогнозов выполнять параллельно.",
    )


class AnalyticsSettings(BaseModel):
    """Параметры расчёта статистики движения по GPS-наблюдениям.

    Статистика строится по истории ``vehicle_positions`` без расписаний:
    посещения остановок определяются геозонами вдоль подмаршрутов, а норма
    интервала — медиана фактических интервалов между прибытиями. Поэтому
    настройки описывают геометрию и допуски, а не плановые расписания.

    ``utc_offset_hours`` переводит UTC-метки портала в местное время города:
    день, часть дня и час считаются по местным часам. По умолчанию это
    Сургут — UTC+5.

    Норма прибытия берётся из эталонного расписания (``reference_schedules``),
    если для пары «маршрут — остановка» оно импортировано. Иначе используется
    медиана фактических интервалов — она же остаётся метрикой регулярности.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    utc_offset_hours: int = Field(
        default=5,
        ge=-12,
        le=14,
        description="Смещение местного времени относительно UTC, часы.",
    )
    stop_radius_m: float = Field(
        default=45.0,
        gt=0,
        le=500,
        description="Радиус геозоны остановки, метры.",
    )
    visit_dedupe_s: int = Field(
        default=120,
        ge=0,
        le=3600,
        description="Окно подавления повторных посещений одной остановки, секунды.",
    )
    min_interval_s: int = Field(
        default=60,
        ge=0,
        le=3600,
        description="Минимальный интервал между прибытиями, секунды.",
    )
    max_interval_s: int = Field(
        default=3600,
        ge=60,
        le=21_600,
        description="Максимальный интервал между прибытиями, секунды.",
    )
    max_segment_gap_s: int = Field(
        default=180,
        ge=10,
        le=3600,
        description=(
            "Наибольший разрыв между GPS-метками, при котором ещё проверяется "
            "пересечение отрезка с геозоной остановки, секунды."
        ),
    )
    tolerance_minutes: int = Field(
        default=3,
        ge=0,
        le=60,
        description="Допуск отклонения от ожидаемого интервала, минуты.",
    )
    interval_tolerance_minutes: int = Field(
        default=5,
        ge=0,
        le=60,
        description="Допуск регулярности интервала, минуты.",
    )
    paired_gap_minutes: int = Field(
        default=5,
        ge=0,
        le=60,
        description="Интервал, при котором прибытие считается сдвоенным, минуты.",
    )
    schedule_match_minutes: int = Field(
        default=10,
        ge=1,
        le=120,
        description=(
            "Окно сопоставления фактического прибытия с плановым временем расписания, минуты."
        ),
    )
    stuck_points: int = Field(
        default=5,
        ge=2,
        le=100,
        description=(
            "Сколько подряд идущих GPS-меток с одинаковыми координатами "
            "считать залипанием приёмника."
        ),
    )
    off_route_tolerance_m: float = Field(
        default=400.0,
        gt=0,
        le=5000,
        description=(
            "Расстояние от движущейся GPS-метки до полилинии подмаршрута, выше "
            "которого метка считается точкой вне линии, метры. Если полилиния "
            "не импортирована, используется расстояние до ближайшей остановки."
        ),
    )
    max_positions: int = Field(
        default=500_000,
        ge=1_000,
        le=5_000_000,
        description=("Предел числа GPS-меток, обрабатываемых за один запрос статистики."),
    )
    lookback_months: int = Field(
        default=6,
        ge=1,
        le=24,
        description="Сколько последних месяцев показывать в динамике.",
    )
    cache_ttl_s: float = Field(
        default=30.0,
        ge=0,
        le=3600,
        description=(
            "Время жизни кэша результатов расчёта статистики, секунды. ``0`` отключает кэширование."
        ),
    )


class Settings(BaseSettings):
    """Настройки процесса, загружаемые из окружения и файла ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix="SURBUS_",
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
        case_sensitive=False,
    )

    PROJECT_NAME: str = "Surbus"
    VERSION: str = "0.1.0"
    DESCRIPTION: str = (
        "Surbus — сервис аналитики пунктуальности городского транспорта. "
        "Публичный API реализует протокол команд контроллеров "
        "Api10CommonController и Api10TransportPortalController."
    )
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = False

    # ``sqlite+aiosqlite`` используется для локальной разработки. Чтобы
    # перейти на PostgreSQL, задайте, например,
    # ``SURBUS_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/surbus``.
    # Относительный путь SQLite автоматически приводится к ``backend/surbus.db``.
    DATABASE_URL: str = "sqlite+aiosqlite:///./surbus.db"
    SQL_ECHO: bool = False

    @field_validator("DATABASE_URL")
    @classmethod
    def _resolve_sqlite_path(cls, value: str) -> str:
        """Привести относительный путь SQLite к абсолютному внутри ``backend``."""

        return _absolutize_sqlite_url(value)

    ROUTE_GEOMETRY_CACHE_TTL_S: float = Field(
        default=300.0,
        ge=0,
        le=86_400,
        description=(
            "Время жизни кэша полной геометрии маршрутов, секунды. ``0`` отключает кэширование."
        ),
    )
    ADDRESS_SEARCH_RADIUS_M: float = Field(
        default=500.0,
        gt=0,
        le=50_000,
        description="Максимальное расстояние поиска адреса по координатам, метры.",
    )
    ADDRESS_SEARCH_LIMIT: int = Field(
        default=500,
        ge=1,
        le=10_000,
        description="Максимальное число кандидатов, проверяемых при поиске адреса.",
    )

    CONTROLLER: ControllerSettings = Field(default_factory=ControllerSettings)
    # Контроллер транспортного портала обслуживает команды прогнозов и
    # расписаний (``ct = 26``). Тип и номер контроллера заданы по умолчанию;
    # токен и регион наследуют значения ``ControllerSettings`` и могут быть
    # переопределены переменными ``SURBUS_TRANSPORT_PORTAL_CONTROLLER__*``.
    TRANSPORT_PORTAL_CONTROLLER: ControllerSettings = Field(
        default_factory=lambda: ControllerSettings(
            type="Api10TransportPortalController",
            id=26,
        )
    )
    # Источник данных для ``python -m app.cli sync-portal``.
    PORTAL: PortalSettings = Field(default_factory=PortalSettings)
    # Фоновый сбор GPS-наблюдений (REST ``/api/v1/vehicles-positions``).
    COLLECTOR: CollectorSettings = Field(default_factory=CollectorSettings)
    # Расчёт статистики движения по истории GPS (REST ``/api/v1/analytics``).
    ANALYTICS: AnalyticsSettings = Field(default_factory=AnalyticsSettings)


settings = Settings()
