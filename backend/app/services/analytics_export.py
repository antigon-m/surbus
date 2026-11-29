"""Выгрузка отчёта статистики движения в CSV и XLSX.

Выгружается тот же отчёт, что возвращает ``GET /api/v1/analytics/overview``:
показатели уже посчитаны с учётом фильтров панели, поэтому модуль только
раскладывает их по таблицам и не пересчитывает метрики.

Подписи маршрутов и остановок передаёт эндпоинт: сервис статистики оперирует
только идентификаторами, а в выгрузке нужны человекочитаемые названия.

CSV рассчитан на русскую локаль табличных редакторов: разделитель — точка с
запятой, десятичная запятая, кодировка UTF-8 с BOM. XLSX содержит отдельный
лист на каждую таблицу.
"""

import io
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.schemas.analytics import AnalyticsCounts, AnalyticsOverview

_CSV_DELIMITER = ";"
_CSV_BOM = "\ufeff"

_DAY_TYPE_LABELS = {
    "": "все дни",
    "weekdays": "будни",
    "weekends": "выходные",
}
_PART_LABELS = {
    "": "весь день",
    "morning": "утро (06–12)",
    "afternoon": "день (12–17)",
    "evening": "вечер (17–24)",
}
_PLAN_LABELS = {
    "schedule": "плановое расписание",
    "median": "медиана фактических интервалов",
}

_Cell = str | int | float | None


@dataclass(slots=True)
class _Table:
    """Таблица выгрузки: заголовок листа, шапка и строки."""

    title: str
    header: Sequence[str]
    rows: list[list[_Cell]] = field(default_factory=list)


def build_csv(
    report: AnalyticsOverview,
    *,
    routes: Mapping[int, str],
    stops: Mapping[int, str],
) -> bytes:
    """Собрать CSV-выгрузку отчёта."""

    lines: list[str] = []
    for table in _tables(report, routes, stops):
        lines.append(_csv_line([table.title]))
        lines.append(_csv_line(table.header))
        lines.extend(_csv_line([_csv_cell(value) for value in row]) for row in table.rows)
        lines.append("")
    return (_CSV_BOM + "\r\n".join(lines)).encode("utf-8")


def build_xlsx(
    report: AnalyticsOverview,
    *,
    routes: Mapping[int, str],
    stops: Mapping[int, str],
) -> bytes:
    """Собрать XLSX-выгрузку отчёта: лист на каждую таблицу."""

    workbook = Workbook()
    workbook.remove(workbook.worksheets[0])
    bold = Font(bold=True)

    for table in _tables(report, routes, stops):
        sheet = workbook.create_sheet(table.title[:31])
        sheet.append(list(table.header))
        for cell in sheet[1]:
            cell.font = bold
        for row in table.rows:
            sheet.append(list(row))
        sheet.freeze_panes = "A2"
        _fit_columns(sheet)

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _tables(
    report: AnalyticsOverview,
    routes: Mapping[int, str],
    stops: Mapping[int, str],
) -> list[_Table]:
    """Собрать все таблицы отчёта в порядке выгрузки."""

    return [
        _parameters_table(report, routes, stops),
        _summary_table(report),
        _counts_table("Маршруты", "Маршрут", report.ranking.route, routes, "Маршрут"),
        _counts_table("Остановки", "Остановка", report.ranking.stop, stops, "Остановка"),
        _carriers_table(report),
        _hours_table(report),
        _defects_table(report),
    ]


def _parameters_table(
    report: AnalyticsOverview,
    routes: Mapping[int, str],
    stops: Mapping[int, str],
) -> _Table:
    """Таблица параметров расчёта: период и активные фильтры."""

    period = report.period
    rows: list[list[_Cell]] = [
        ["Месяц", period.month],
        ["Начало периода (UTC)", period.since.isoformat(timespec="seconds")],
        ["Конец периода (UTC)", period.until.isoformat(timespec="seconds")],
        ["Тип дней", _DAY_TYPE_LABELS.get(period.day_type, period.day_type)],
        ["Часть дня", _PART_LABELS.get(period.part_id, period.part_id)],
        ["Маршрут", routes.get(period.route_id, "") if period.route_id else "все"],
        ["Остановка", stops.get(period.stop_id, "") if period.stop_id else "все"],
        ["Направление", period.subroute_id if period.subroute_id else "все"],
        ["Меток GPS", report.meta.positions],
        ["Посещений остановок", report.meta.visits],
        ["Сформирован (UTC)", report.generated_at.isoformat(timespec="seconds")],
        [
            "Источник нормы",
            ", ".join(_PLAN_LABELS.get(source, source) for source in report.meta.plan_sources)
            or "нет данных",
        ],
    ]
    if report.meta.truncated:
        rows.append(["Ограничение", "расчёт ограничен лимитом наблюдений"])
    return _Table(title="Параметры", header=("Показатель", "Значение"), rows=rows)


def _summary_table(report: AnalyticsOverview) -> _Table:
    """Таблица сводных показателей."""

    summary = report.summary
    rows: list[list[_Cell]] = [
        ["Прибытий в расчёте", summary.count],
        ["Доля в допуске, %", summary.rate],
        ["Индекс пунктуальности", summary.score],
        ["Среднее отклонение, мин", summary.average],
        ["Медиана отклонения, мин", summary.median],
        ["Среднее опоздание, мин", summary.late_average],
        ["Медиана опозданий, мин", summary.late_median],
        ["Раньше графика, рейсов", summary.early],
        ["Доля ранних, %", summary.early_rate],
        ["Выпавшие рейсы", _or_no_schedule(summary.missed)],
        ["Без наблюдения GPS", _or_no_schedule(summary.missing)],
        ["Отменённые рейсы", _or_no_schedule(summary.cancelled)],
        ["P90 опозданий, мин", summary.p90],
        ["P95 опозданий, мин", summary.p95],
        ["Регулярность интервалов, %", report.intervals.rate],
        ["Сдвоенных прибытий", report.intervals.paired],
    ]
    for tail in summary.tails:
        rows.append([f"Доля опозданий >{tail.threshold} мин, %", tail.rate])
    return _Table(title="Сводка", header=("Показатель", "Значение"), rows=rows)


def _counts_table(
    title: str,
    label: str,
    counters: Mapping[int, AnalyticsCounts],
    labels: Mapping[int, str],
    fallback: str,
) -> _Table:
    """Таблица агрегатов по маршрутам или остановкам.

    Строки упорядочены по модулю среднего отклонения по убыванию: первыми идут
    те, кто сильнее всего отклонился от нормы, — так выгрузка повторяет
    сортировку панели.
    """

    rows = [
        (
            labels.get(key, f"{fallback} {key}"),
            counts,
        )
        for key, counts in counters.items()
    ]
    rows.sort(key=lambda item: (-abs(item[1].average or 0.0), item[0]))
    return _Table(
        title=title,
        header=(label, "Прибытий", "В допуске, %", "Индекс", "Среднее отклонение, мин"),
        rows=[
            [name, counts.count, counts.rate, counts.score, counts.average] for name, counts in rows
        ],
    )


def _carriers_table(report: AnalyticsOverview) -> _Table:
    """Таблица перевозчиков: уже отсортирована по доле опозданий."""

    return _Table(
        title="Перевозчики",
        header=(
            "Перевозчик",
            "Маршрутов",
            "Прибытий",
            "В допуске, %",
            "Индекс",
            "Опозданий",
            "Доля опозданий, %",
            "Среднее отклонение, мин",
            "Медиана отклонения, мин",
            "Номера маршрутов",
        ),
        rows=[
            [
                carrier.name,
                carrier.routes,
                carrier.count,
                carrier.rate,
                carrier.score,
                carrier.late,
                carrier.late_share,
                carrier.average_delay,
                carrier.median_delay,
                " ".join(carrier.route_numbers),
            ]
            for carrier in report.carriers.entries
        ],
    )


def _hours_table(report: AnalyticsOverview) -> _Table:
    """Таблица показателей по часам ожидаемого прибытия."""

    return _Table(
        title="Часы",
        header=("Час", "Прибытий", "В допуске, %", "Индекс", "Среднее отклонение, мин"),
        rows=[
            [f"{hour:02d}:00", counts.count, counts.rate, counts.score, counts.average]
            for hour, counts in sorted(report.hours.items())
        ],
    )


def _defects_table(report: AnalyticsOverview) -> _Table:
    """Таблица счётчиков дефектных GPS-наблюдений."""

    defects = report.meta.defects
    return _Table(
        title="Дефекты",
        header=("Показатель", "Количество"),
        rows=[
            ["Резкие скачки координат", defects.big_jump],
            ["Залипания приёмника", defects.stuck],
            ["Точки вне линии", defects.off_route],
            ["Потери GPS", defects.gps_loss],
        ],
    )


def _or_no_schedule(value: int | None) -> _Cell:
    """Значение метрики, зависящей от расписания."""

    return "нет расписания" if value is None else value


def _csv_cell(value: _Cell) -> str:
    """Отформатировать значение ячейки CSV для русской локали."""

    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.1f}".replace(".", ",")
    return str(value)


def _csv_line(cells: Sequence[str]) -> str:
    """Собрать строку CSV с экранированием разделителя и кавычек."""

    escaped = []
    for cell in cells:
        if any(char in cell for char in (_CSV_DELIMITER, '"', "\n", "\r")):
            cell = '"' + cell.replace('"', '""') + '"'
        escaped.append(cell)
    return _CSV_DELIMITER.join(escaped)


def _fit_columns(sheet: Worksheet) -> None:
    """Подобрать ширину колонок по содержимому."""

    for column in sheet.columns:
        width = max(len(_text(cell.value)) for cell in column)
        letter = get_column_letter(column[0].column or 1)
        sheet.column_dimensions[letter].width = min(60, max(10, width + 2))


def _text(value: object) -> str:
    """Текстовое представление значения для оценки ширины колонки."""

    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.1f}"
    return str(value)
