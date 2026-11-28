"""Импорт загруженных xlsx-файлов.

Модуль отделяет HTTP-загрузку от разбора и записи: endpoint передаёт имена и
содержимое файлов, а здесь выполняются временные файлы, транзакции и отчёты.
"""

from __future__ import annotations

import json
import tempfile
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from zipfile import BadZipFile

from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.importers.reference_schedules.service import (
    ImportOptions,
    ReferenceScheduleImportService,
    WorkbookReport,
)


def parse_station_map(raw: str | None) -> dict[str, int]:
    """Разобрать JSON-карту «название остановки → station_id»."""

    if not raw:
        return {}
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("station_map: некорректный JSON") from exc
    if not isinstance(payload, dict):
        raise ValueError("station_map должен быть объектом")
    result: dict[str, int] = {}
    for name, station_id in payload.items():
        try:
            result[str(name)] = int(station_id)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"station_map: некорректный station_id для «{name}»") from exc
    return result


async def import_uploaded_files(
    session: AsyncSession,
    files: Sequence[tuple[str, bytes]],
    options: ImportOptions,
) -> list[WorkbookReport]:
    """Импортировать загруженные файлы по одному и вернуть отчёты."""

    importer = ReferenceScheduleImportService(session)
    reports: list[WorkbookReport] = []
    with tempfile.TemporaryDirectory(prefix="surbus-schedules-") as directory:
        for raw_name, content in files:
            safe_name = Path(raw_name).name or "upload.xlsx"
            if Path(safe_name).suffix.casefold() != ".xlsx":
                raise ValueError(f"Файл «{safe_name}» должен быть в формате .xlsx")
            path = Path(directory) / safe_name
            path.write_bytes(content)
            try:
                report = await importer.import_workbook(path, options)
                if report.ok:
                    await session.commit()
                else:
                    await session.rollback()
            except (OSError, InvalidFileException, BadZipFile, SQLAlchemyError, ValueError) as exc:
                await session.rollback()
                report = WorkbookReport(path=path)
                report.errors.append(str(exc))
            reports.append(replace(report, path=Path(safe_name)))
    return reports
