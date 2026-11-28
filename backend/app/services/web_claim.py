"""Бизнес-логика команд работы с обращениями пользователей.

Модуль обслуживает команды ``likeWebClaim.php``, ``dislikeWebClaim.php``,
``addWebClaim.php``, ``getWebClaims.php`` и ``getWebClaimImage.php``.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.db.models.web_claim import WebClaim, WebClaimImage, WebClaimVote
from app.repositories.web_claim import WebClaimRepository, WebClaimVoteRepository
from app.schemas.web_claim import (
    GetWebClaimImageData,
    WebClaimEntity,
    WebClaimsData,
    WebClaimStatusEntity,
    WebClaimTypeEntity,
    WebClaimTypesData,
    WebClaimVoteData,
    WebClaimVoteResult,
)


@dataclass(slots=True)
class ClaimImagePayload:
    """Содержимое одного загруженного файла-картинки."""

    file_name: str | None
    content_type: str
    data: bytes


@dataclass(slots=True)
class WebClaimCreateData:
    """Данные нового обращения, извлечённые из формы ``addWebClaim.php``."""

    title: str
    content: str | None
    contact_email: str | None
    wuid: int
    type_id: int
    lat: float
    lng: float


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


@dataclass(slots=True)
class WebClaimService:
    """Создаёт обращения и отдаёт их список и приложенные картинки."""

    _repository: WebClaimRepository
    _votes: WebClaimVoteRepository

    async def create(
        self,
        data: WebClaimCreateData,
        images: Sequence[ClaimImagePayload] = (),
    ) -> int:
        """Создать обращение вместе с картинками и вернуть его идентификатор."""

        claim = WebClaim(
            title=data.title,
            content=data.content,
            contact_email=data.contact_email,
            wuid=data.wuid,
            type_id=data.type_id,
            lat=data.lat,
            lng=data.lng,
        )
        for image in images:
            claim.images.append(
                WebClaimImage(
                    file_name=image.file_name,
                    content_type=image.content_type,
                    data=image.data,
                )
            )

        self._repository.add(claim)
        await self._repository.flush()
        claim_id = claim.id
        await self._repository.commit()
        return claim_id

    async def get_claim(self, claim_id: int, wuid: int) -> WebClaimEntity | None:
        """Вернуть обращение с итогами голосования для пользователя."""

        claim = await self._repository.get(claim_id)
        if claim is None:
            return None

        likes, dislikes = await self._votes.count_votes(claim_id)
        liked = await self._votes.liked_claim_ids(wuid, [claim_id])
        return self._to_entity(
            claim,
            like=claim_id in liked,
            likes=likes,
            dislikes=dislikes,
        )

    async def load(self, data: WebClaimsData) -> list[WebClaimEntity]:
        """Вернуть обращения с итогами голосования для пользователя."""

        claims = await self._repository.fetch(q=data.q, created_on=data.date)
        claim_ids = [claim.id for claim in claims]
        counts = await self._votes.counts_by_claim_ids(claim_ids)
        liked = await self._votes.liked_claim_ids(data.wuid, claim_ids)

        entities: list[WebClaimEntity] = []
        for claim in claims:
            likes, dislikes = counts.get(claim.id, (0, 0))
            entities.append(
                self._to_entity(
                    claim,
                    like=claim.id in liked,
                    likes=likes,
                    dislikes=dislikes,
                )
            )
        return entities

    async def get_image(self, data: GetWebClaimImageData) -> WebClaimImage | None:
        """Вернуть картинку обращения по её идентификатору."""

        return await self._repository.get_image(data.image_id)

    async def load_types(self, data: WebClaimTypesData) -> list[WebClaimTypeEntity]:
        """Вернуть справочник типов обращений."""

        types = await self._repository.fetch_types()
        return [WebClaimTypeEntity.model_validate(item) for item in types]

    @staticmethod
    def _to_entity(
        claim: WebClaim,
        *,
        like: bool,
        likes: int,
        dislikes: int,
    ) -> WebClaimEntity:
        return WebClaimEntity(
            id=claim.id,
            title=claim.title,
            content=claim.content,
            creation_time_utc=claim.created_at,
            response=claim.response,
            lat=claim.lat,
            lng=claim.lng,
            type=(
                WebClaimTypeEntity.model_validate(claim.type) if claim.type is not None else None
            ),
            status=(
                WebClaimStatusEntity.model_validate(claim.status)
                if claim.status is not None
                else None
            ),
            like=like,
            total_likes=likes,
            total_dislikes=dislikes,
            image_ids=[image.id for image in claim.images],
        )
