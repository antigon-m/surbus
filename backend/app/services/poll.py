"""Бизнес-логика команд опросов портала."""

from dataclasses import dataclass

from app.db.models.poll import PollAnswer
from app.repositories.poll import PollRepository
from app.schemas.poll import (
    AddPollAnswerData,
    PollAnswerResult,
    PollByIdData,
    PollDetailsEntity,
    PollEntity,
    PollQuestionStatisticsEntity,
    PollsData,
    PollStatisticsData,
    PollStatisticsEntity,
    PollStatisticsOptionEntity,
)

_OK = "ok"
_ALREADY_ANSWERED = "already answered"


@dataclass(slots=True)
class PollService:
    """Читает опросы, принимает ответы и считает статистику."""

    _repository: PollRepository

    async def load(self, data: PollsData) -> list[PollEntity]:
        """Вернуть страницу опросов."""

        polls = await self._repository.fetch(skip=data.skip, take=data.take)
        return [PollEntity.model_validate(poll) for poll in polls]

    async def get(self, data: PollByIdData) -> PollDetailsEntity | None:
        """Вернуть опрос с вопросами или ``None``, если его нет."""

        poll = await self._repository.get(data.poll_id)
        if poll is None:
            return None
        return PollDetailsEntity.model_validate(poll)

    async def answer(self, data: AddPollAnswerData) -> PollAnswerResult | None:
        """Сохранить ответы пользователя и вернуть обновлённую статистику.

        Повторный ответ того же пользователя не сохраняется: команда сообщает
        ``result = "already answered"`` и возвращает текущую статистику.
        """

        poll = await self._repository.get(data.poll_id)
        if poll is None:
            return None

        if data.wuid is not None and await self._repository.has_answer(
            poll_id=data.poll_id,
            wuid=data.wuid,
        ):
            result = _ALREADY_ANSWERED
        else:
            self._repository.add_answers(
                [
                    PollAnswer(
                        poll_id=data.poll_id,
                        question_id=item.question_id,
                        option_id=item.option_id,
                        own_answer_text=item.own_answer_text,
                        wuid=data.wuid,
                    )
                    for item in data.answers
                ]
            )
            await self._repository.flush()
            result = _OK

        statistics = await self._build_statistics(data.poll_id)
        await self._repository.commit()
        return PollAnswerResult(result=result, statistics=statistics)

    async def statistics(self, data: PollStatisticsData) -> PollStatisticsEntity | None:
        """Вернуть статистику опроса или ``None``, если его нет."""

        poll = await self._repository.get(data.poll_id)
        if poll is None:
            return None
        return await self._build_statistics(data.poll_id)

    async def _build_statistics(self, poll_id: int) -> PollStatisticsEntity:
        total_users, rows = await self._repository.statistics(poll_id)

        grouped: dict[int, list[PollStatisticsOptionEntity]] = {}
        for question_id, option_id, count in rows:
            grouped.setdefault(question_id, []).append(
                # Собственные ответы (option_id = None) агрегируются под 0,
                # как это делает клиент портала при отображении статистики.
                PollStatisticsOptionEntity(option_id=option_id or 0, count=count)
            )

        return PollStatisticsEntity(
            total_users=total_users,
            answers=[
                PollQuestionStatisticsEntity(question_id=question_id, statistics=items)
                for question_id, items in grouped.items()
            ],
        )
