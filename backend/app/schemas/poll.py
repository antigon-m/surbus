"""Схемы команд опросов портала.

Модуль описывает команды ``getPolls.php``, ``getPollById.php``,
``addPollAnswer.php`` и ``getPollStatisticsById.php``. Все они обслуживаются
контроллером транспортного портала (``ct = 26``).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CommandResponse


class PollsData(BaseModel):
    """Параметры выполнения команды ``getPolls.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    skip: int = Field(default=0, ge=0, description="Сколько записей пропустить.")
    take: int | None = Field(
        default=None,
        ge=0,
        le=1000,
        description="Сколько записей вернуть (не более 1000). Без значения — все записи.",
    )


class GetPollsRequest(BaseModel):
    """Тело запроса команды ``getPolls.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getPolls.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "skip": 0, "take": 20},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getPolls.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: PollsData = Field(
        default_factory=PollsData,
        description="Настройки для выполнения команды.",
    )


class PollByIdData(BaseModel):
    """Параметры выполнения команды ``getPollById.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    poll_id: int = Field(alias="pollId", description="Идентификатор опроса.")


class GetPollByIdRequest(BaseModel):
    """Тело запроса команды ``getPollById.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getPollById.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "pollId": 1},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getPollById.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: PollByIdData = Field(description="Настройки для выполнения команды.")


class PollAnswerItem(BaseModel):
    """Один ответ пользователя на вопрос опроса."""

    model_config = ConfigDict(populate_by_name=True)

    question_id: int = Field(
        alias="questionId",
        description="Идентификатор вопроса.",
    )
    option_id: int | None = Field(
        default=None,
        alias="optionId",
        description="Идентификатор выбранного варианта ответа.",
    )
    own_answer_text: str | None = Field(
        default=None,
        alias="ownAnswerText",
        description="Собственный вариант ответа (если он предусмотрен опросом).",
    )


class AddPollAnswerData(BaseModel):
    """Параметры выполнения команды ``addPollAnswer.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    poll_id: int = Field(alias="pollId", description="Идентификатор опроса.")
    answers: list[PollAnswerItem] = Field(
        min_length=1,
        description="Ответы пользователя на вопросы опроса.",
    )


class AddPollAnswerRequest(BaseModel):
    """Тело запроса команды ``addPollAnswer.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "addPollAnswer.php",
                    "reg": 86002,
                    "data": {
                        "wuid": 1,
                        "pollId": 1,
                        "answers": [{"questionId": 1, "optionId": 2}],
                    },
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["addPollAnswer.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: AddPollAnswerData = Field(description="Настройки для выполнения команды.")


class PollStatisticsData(BaseModel):
    """Параметры выполнения команды ``getPollStatisticsById.php``."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    poll_id: int = Field(alias="pollId", description="Идентификатор опроса.")


class GetPollStatisticsByIdRequest(BaseModel):
    """Тело запроса команды ``getPollStatisticsById.php``."""

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "t": "11111111-50b3-4fec-b922-8a50a1d38366",
                    "ct": 26,
                    "cd": "getPollStatisticsById.php",
                    "reg": 86002,
                    "data": {"wuid": 1, "pollId": 1},
                }
            ]
        },
    )

    t: str = Field(
        min_length=1,
        description="Токен: временный (полученный после команды login) или постоянный.",
    )
    ct: int = Field(description="Номер контроллера.")
    cd: Literal["getPollStatisticsById.php"] = Field(description="Название команды.")
    reg: int = Field(description="Идентификатор региона.")
    data: PollStatisticsData = Field(description="Настройки для выполнения команды.")


class PollEntity(BaseModel):
    """Краткое представление опроса."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    title: str = Field(description="Заголовок.")
    content: str = Field(description="Содержание.")


class PollOptionEntity(BaseModel):
    """Вариант ответа на вопрос опроса."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    text: str = Field(description="Текст варианта ответа.")
    order: int = Field(description="Номер по порядку.")


class PollQuestionEntity(BaseModel):
    """Вопрос опроса с вариантами ответа."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    text: str = Field(description="Текст вопроса.")
    order: int = Field(description="Номер по порядку.")
    options: list[PollOptionEntity] = Field(
        default_factory=list,
        description="Варианты ответа.",
    )


class PollDetailsEntity(BaseModel):
    """Опрос с вопросами и вариантами ответа."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор.")
    title: str = Field(description="Заголовок.")
    content: str = Field(description="Содержание.")
    questions: list[PollQuestionEntity] = Field(
        default_factory=list,
        description="Вопросы опроса.",
    )


class PollStatisticsOptionEntity(BaseModel):
    """Статистика по одному варианту ответа."""

    option_id: int = Field(
        serialization_alias="optionId",
        description="Идентификатор варианта ответа (0 — собственные ответы).",
    )
    count: int = Field(description="Количество ответов.")


class PollQuestionStatisticsEntity(BaseModel):
    """Статистика по одному вопросу опроса."""

    question_id: int = Field(
        serialization_alias="questionId",
        description="Идентификатор вопроса.",
    )
    statistics: list[PollStatisticsOptionEntity] = Field(
        default_factory=list,
        description="Распределение ответов по вариантам.",
    )


class PollStatisticsEntity(BaseModel):
    """Статистика прохождения опроса."""

    total_users: int = Field(
        serialization_alias="totalUsers",
        description="Количество пользователей, прошедших опрос.",
    )
    answers: list[PollQuestionStatisticsEntity] = Field(
        default_factory=list,
        description="Статистика по вопросам.",
    )


class PollAnswerResult(BaseModel):
    """Результат отправки ответов на опрос."""

    result: str = Field(
        description="Результат: `ok` или `already answered`, если опрос уже пройден.",
    )
    statistics: PollStatisticsEntity | None = Field(
        default=None,
        description="Обновлённая статистика опроса.",
    )


class GetPollsResponse(CommandResponse[list[PollEntity]]):
    """Ответ команды ``getPolls.php``."""


class GetPollByIdResponse(CommandResponse[PollDetailsEntity]):
    """Ответ команды ``getPollById.php``."""


class AddPollAnswerResponse(CommandResponse[PollAnswerResult]):
    """Ответ команды ``addPollAnswer.php``."""


class GetPollStatisticsByIdResponse(CommandResponse[PollStatisticsEntity]):
    """Ответ команды ``getPollStatisticsById.php``."""


class RestPollAnswerRequest(BaseModel):
    """Тело REST-запроса отправки ответов на опрос."""

    model_config = ConfigDict(populate_by_name=True)

    wuid: int | None = Field(
        default=None,
        description="Идентификатор пользователя, от имени которого выполняется команда.",
    )
    answers: list[PollAnswerItem] = Field(
        min_length=1,
        description="Ответы пользователя на вопросы опроса.",
    )
