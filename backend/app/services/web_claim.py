"""Бизнес-логика команд ``likeWebClaim.php`` и ``dislikeWebClaim.php``."""

from dataclasses import dataclass

from app.db.models.web_claim import WebClaimVote
from app.repositories.web_claim import WebClaimVoteRepository
from app.schemas.web_claim import WebClaimVoteData, WebClaimVoteResult


@dataclass(slots=True)
class WebClaimVoteService:
    """Фиксирует оценку пользователя и возвращает итог голосования."""

    _repository: WebClaimVoteRepository

    async def cast_vote(self, data: WebClaimVoteData, *, value: int) -> WebClaimVoteResult:
        """Поставить оценку ``value`` и вернуть состояние голосования.

        Голос идемпотентен: повторная оценка тем же значением не создаёт новую
        запись, а смена оценки заменяет предыдущую.
        """

        vote = await self._repository.get(
            wuid=data.wuid,
            web_claim_id=data.web_claim_id,
        )
        if vote is None:
            self._repository.add(
                WebClaimVote(
                    wuid=data.wuid,
                    web_claim_id=data.web_claim_id,
                    value=value,
                )
            )
        else:
            vote.value = value
        await self._repository.flush()

        likes, dislikes = await self._repository.count_votes(data.web_claim_id)
        await self._repository.commit()

        return WebClaimVoteResult(
            web_claim_id=data.web_claim_id,
            likes=likes,
            dislikes=dislikes,
            value=value,
        )
