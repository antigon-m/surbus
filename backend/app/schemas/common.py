"""Общие схемы протокола команд."""

from pydantic import BaseModel, Field

from app.core.enums import CommandResult


class CommandResponse[T](BaseModel):
    """Конверт, возвращаемый каждым эндпоинтом команды."""

    r: CommandResult = Field(
        description="Результат выполнения: `ok`, `fail`, `denied` или `no auth`.",
    )
    reason: str | None = Field(
        default=None,
        description="Текстовый код ошибки (если `r` равно `fail`, `denied` или `no auth`).",
    )
    message: str | None = Field(
        default=None,
        description="Расшифровка ошибки (если `r` не равно `ok`).",
    )
    data: T | None = Field(
        default=None,
        description="Данные, возвращаемые при успешном выполнении команды.",
    )


class CommandErrorResponse(BaseModel):
    """Конверт ошибки, возвращаемый, когда команда отклонена до выполнения."""

    r: CommandResult = Field(
        description="Результат выполнения: `denied` или `no auth`.",
    )
    reason: str = Field(description="Машиночитаемый код ошибки.")
    message: str = Field(description="Расшифровка ошибки для пользователя.")
