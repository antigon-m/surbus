"""Эндпоинты оценки обращений пользователей.

Модуль содержит два варианта API:

* ``POST /likeWebClaim.php`` и ``POST /dislikeWebClaim.php`` — команды
  протокола ``Api10CommonController`` с проверкой токена, номера контроллера и
  региона;
* ``POST /addWebClaim.php`` — добавление обращения (``multipart/form-data``);
* ``POST /getWebClaims.php`` — список обращений;
* ``POST /getWebClaimImage.php`` — картинка обращения (``image/*``);
* ``POST /api/v1/web-claims/{web_claim_id}/like`` и
  ``POST /api/v1/web-claims/{web_claim_id}/dislike`` — REST-ресурсы для
  доверенных клиентов, которым не нужно передавать учётные данные
  контроллера: они берутся из настроек сервера. Идентификатор пользователя
  передаётся параметром запроса ``wuid``;
* ``GET /api/v1/web-claims``, ``POST /api/v1/web-claims`` и
  ``GET /api/v1/web-claim-images/{image_id}`` — REST-варианты команд
  ``getWebClaims.php``, ``addWebClaim.php`` и ``getWebClaimImage.php``.
"""

import datetime
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    File,
    Form,
    HTTPException,
    Path,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import JSONResponse, Response

from app.api.deps import (
    ControllerAuthorizerDep,
    WebClaimServiceDep,
    WebClaimVoteServiceDep,
)
from app.core.enums import CommandResult
from app.schemas.common import CommandErrorResponse
from app.schemas.web_claim import (
    AddWebClaimResponse,
    DislikeWebClaimRequest,
    DislikeWebClaimResponse,
    GetWebClaimImageData,
    GetWebClaimImageRequest,
    GetWebClaimsRequest,
    GetWebClaimsResponse,
    GetWebClaimTypesRequest,
    GetWebClaimTypesResponse,
    LikeWebClaimRequest,
    LikeWebClaimResponse,
    WebClaimEntity,
    WebClaimsData,
    WebClaimTypeEntity,
    WebClaimTypesData,
    WebClaimVoteData,
    WebClaimVoteResult,
)
from app.services.web_claim import ClaimImagePayload, WebClaimCreateData

router = APIRouter(tags=["Protocol: Web claims"])
rest_router = APIRouter(tags=["REST API: Web claims"])


@router.post(
    "/likeWebClaim.php",
    response_model=LikeWebClaimResponse,
    summary="Добавить оценку «за» для обращения",
    description=(
        "Выставляет обращению оценку «за» от имени пользователя `wuid`. "
        "Пользователь может голосовать за обращение только один раз: повторный "
        "голос заменяет предыдущую оценку.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с итогом голосования по обращению.",
)
async def like_web_claim(
    request: LikeWebClaimRequest,
    authorizer: ControllerAuthorizerDep,
    service: WebClaimVoteServiceDep,
) -> LikeWebClaimResponse:
    """Выполнить команду ``likeWebClaim.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return LikeWebClaimResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    result = await service.cast_vote(request.data, value=1)
    return LikeWebClaimResponse(r=CommandResult.OK, data=result)


@router.post(
    "/dislikeWebClaim.php",
    response_model=DislikeWebClaimResponse,
    summary="Добавить оценку «против» для обращения",
    description=(
        "Выставляет обращению оценку «против» от имени пользователя `wuid`. "
        "Пользователь может голосовать за обращение только один раз: повторный "
        "голос заменяет предыдущую оценку.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с итогом голосования по обращению.",
)
async def dislike_web_claim(
    request: DislikeWebClaimRequest,
    authorizer: ControllerAuthorizerDep,
    service: WebClaimVoteServiceDep,
) -> DislikeWebClaimResponse:
    """Выполнить команду ``dislikeWebClaim.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return DislikeWebClaimResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    result = await service.cast_vote(request.data, value=-1)
    return DislikeWebClaimResponse(r=CommandResult.OK, data=result)


@rest_router.post(
    "/web-claims/{web_claim_id}/like",
    response_model=WebClaimVoteResult,
    summary="Добавить оценку «за» для обращения (REST)",
    description=(
        "REST-вариант команды `likeWebClaim.php`. Выставляет обращению оценку "
        "«за» от имени пользователя `wuid`.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не передаются: "
        "REST-эндпоинт использует конфигурацию сервера. Идентификатор "
        "пользователя передаётся параметром запроса `wuid`."
    ),
    response_description="Итог голосования по обращению.",
)
async def like_web_claim_rest(
    service: WebClaimVoteServiceDep,
    web_claim_id: Annotated[int, Path(description="Идентификатор обращения.")],
    wuid: Annotated[int, Query(description="Идентификатор пользователя.")],
) -> WebClaimVoteResult:
    """Поставить оценку «за» без авторизации по протоколу команд."""

    data = WebClaimVoteData.model_validate({"wuid": wuid, "webClaimId": web_claim_id})
    return await service.cast_vote(data, value=1)


@rest_router.post(
    "/web-claims/{web_claim_id}/dislike",
    response_model=WebClaimVoteResult,
    summary="Добавить оценку «против» для обращения (REST)",
    description=(
        "REST-вариант команды `dislikeWebClaim.php`. Выставляет обращению "
        "оценку «против» от имени пользователя `wuid`.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не передаются: "
        "REST-эндпоинт использует конфигурацию сервера. Идентификатор "
        "пользователя передаётся параметром запроса `wuid`."
    ),
    response_description="Итог голосования по обращению.",
)
async def dislike_web_claim_rest(
    service: WebClaimVoteServiceDep,
    web_claim_id: Annotated[int, Path(description="Идентификатор обращения.")],
    wuid: Annotated[int, Query(description="Идентификатор пользователя.")],
) -> WebClaimVoteResult:
    """Поставить оценку «против» без авторизации по протоколу команд."""

    data = WebClaimVoteData.model_validate({"wuid": wuid, "webClaimId": web_claim_id})
    return await service.cast_vote(data, value=-1)


@rest_router.get(
    "/web-claims",
    response_model=list[WebClaimEntity],
    summary="Получить список обращений (REST)",
    description=(
        "REST-вариант команды `getWebClaims.php`. Возвращает обращения с "
        "вложенными типом и статусом, итогами голосования и идентификаторами "
        "картинок. Параметр `wuid` определяет значение поля `like`; `q` ищет "
        "подстроку в заголовке и содержании, `date` ограничивает выдачу одним "
        "днём (UTC).\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Список обращений.",
)
async def list_web_claims(
    service: WebClaimServiceDep,
    wuid: Annotated[
        int,
        Query(description=("Идентификатор пользователя: определяет его оценку в поле `like`.")),
    ],
    q: Annotated[
        str | None,
        Query(description="Поисковая строка по заголовку и содержанию обращения."),
    ] = None,
    date: Annotated[
        datetime.date | None,
        Query(description="Дата создания обращения в формате ISO 8601 (YYYY-MM-DD)."),
    ] = None,
) -> list[WebClaimEntity]:
    """Вернуть обращения без авторизации по протоколу."""

    data = WebClaimsData.model_validate({"wuid": wuid, "q": q, "date": date})
    return await service.load(data)


@rest_router.post(
    "/web-claims",
    response_model=WebClaimEntity,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить обращение (REST)",
    description=(
        "REST-вариант команды `addWebClaim.php`. Принимает обращение и "
        "приложенные картинки в формате `multipart/form-data` и возвращает "
        "созданную запись.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Созданное обращение.",
)
async def create_web_claim(
    service: WebClaimServiceDep,
    title: Annotated[str, Form(min_length=1, description="Заголовок.")],
    wuid: Annotated[int, Form(description="Идентификатор пользователя.")],
    type_id: Annotated[int, Form(description="Тип заявки.")],
    lat: Annotated[float, Form(ge=-90, le=90, description="Широта.")],
    lng: Annotated[float, Form(ge=-180, le=180, description="Долгота.")],
    content: Annotated[
        str | None,
        Form(description="Содержание."),
    ] = None,
    contact_email: Annotated[
        str | None,
        Form(description="Адрес эл. почты."),
    ] = None,
    images: Annotated[
        list[UploadFile] | None,
        File(description="Картинки обращения."),
    ] = None,
) -> WebClaimEntity:
    """Создать обращение без авторизации по протоколу."""

    payloads = [
        ClaimImagePayload(
            file_name=upload.filename,
            content_type=upload.content_type or "application/octet-stream",
            data=await upload.read(),
        )
        for upload in (images or [])
    ]
    claim_id = await service.create(
        WebClaimCreateData(
            title=title,
            content=content,
            contact_email=contact_email,
            wuid=wuid,
            type_id=type_id,
            lat=lat,
            lng=lng,
        ),
        payloads,
    )
    claim = await service.get_claim(claim_id, wuid)
    if claim is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Обращение не найдено.",
        )
    return claim


@rest_router.get(
    "/web-claim-images/{image_id}",
    response_class=Response,
    summary="Получить картинку обращения (REST)",
    description=(
        "REST-вариант команды `getWebClaimImage.php`. Возвращает бинарное "
        "содержимое картинки обращения; если картинка не найдена — HTTP 404.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    responses={
        200: {
            "description": "Бинарное содержимое картинки.",
            "content": {
                "image/png": {
                    "schema": {"type": "string", "format": "binary"},
                }
            },
        },
        404: {"description": "Картинка не найдена."},
    },
)
async def get_web_claim_image_rest(
    service: WebClaimServiceDep,
    image_id: Annotated[int, Path(description="Идентификатор картинки.")],
) -> Response:
    """Вернуть картинку обращения без авторизации по протоколу."""

    image = await service.get_image(GetWebClaimImageData.model_validate({"imageId": image_id}))
    if image is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Картинка не найдена.",
        )
    return Response(content=image.data, media_type=image.content_type)


@rest_router.get(
    "/web-claim-types",
    response_model=list[WebClaimTypeEntity],
    summary="Получить типы обращений (REST)",
    description=(
        "REST-вариант команды `getWebClaimTypes.php`. Возвращает справочник "
        "типов обращений пользователей.\n\n"
        "Учётные данные контроллера (`t`, `ct`, `reg`) клиентом не "
        "передаются: REST-эндпоинт использует конфигурацию сервера."
    ),
    response_description="Справочник типов обращений.",
)
async def list_web_claim_types(service: WebClaimServiceDep) -> list[WebClaimTypeEntity]:
    """Вернуть типы обращений без авторизации по протоколу."""

    return await service.load_types(WebClaimTypesData())


@router.post(
    "/addWebClaim.php",
    response_model=AddWebClaimResponse,
    summary="Добавить обращение",
    description=(
        "Создаёт обращение вместе с приложенными картинками. Запрос передаётся "
        "в формате `multipart/form-data`; параметры команды (`t`, `ct`, `cd`, "
        "`reg`) и поля обращения (`data.*`) передаются как части формы, файлы — "
        "в поле `data.images`.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт с идентификатором созданного обращения.",
)
async def add_web_claim(
    authorizer: ControllerAuthorizerDep,
    service: WebClaimServiceDep,
    t: Annotated[str, Form(description="Токен.")],
    ct: Annotated[int, Form(description="Номер контроллера.")],
    cd: Annotated[Literal["addWebClaim.php"], Form(description="Название команды.")],
    reg: Annotated[int, Form(description="Идентификатор региона.")],
    title: Annotated[
        str,
        Form(alias="data.title", min_length=1, description="Заголовок."),
    ],
    wuid: Annotated[int, Form(alias="data.wuid", description="Идентификатор пользователя.")],
    type_id: Annotated[int, Form(alias="data.typeId", description="Тип заявки.")],
    lat: Annotated[
        float,
        Form(alias="data.lat", ge=-90, le=90, description="Широта."),
    ],
    lng: Annotated[
        float,
        Form(alias="data.lng", ge=-180, le=180, description="Долгота."),
    ],
    content: Annotated[
        str | None,
        Form(alias="data.content", description="Содержание."),
    ] = None,
    contact_email: Annotated[
        str | None,
        Form(alias="data.contactEmail", description="Адрес эл. почты."),
    ] = None,
    images: Annotated[
        list[UploadFile] | None,
        File(alias="data.images", description="Картинки обращения."),
    ] = None,
) -> AddWebClaimResponse:
    """Выполнить команду ``addWebClaim.php``."""

    failure = authorizer.authorize(token=t, controller_id=ct, region_id=reg)
    if failure is not None:
        return AddWebClaimResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    payloads = [
        ClaimImagePayload(
            file_name=upload.filename,
            content_type=upload.content_type or "application/octet-stream",
            data=await upload.read(),
        )
        for upload in (images or [])
    ]
    claim_id = await service.create(
        WebClaimCreateData(
            title=title,
            content=content,
            contact_email=contact_email,
            wuid=wuid,
            type_id=type_id,
            lat=lat,
            lng=lng,
        ),
        payloads,
    )
    return AddWebClaimResponse(r=CommandResult.OK, data=claim_id)


@router.post(
    "/getWebClaims.php",
    response_model=GetWebClaimsResponse,
    summary="Получить список обращений",
    description=(
        "Возвращает обращения пользователей с вложенными типом и статусом, "
        "итогами голосования и идентификаторами картинок. Параметр `wuid` "
        "определяет значение поля `like` (оценка «за» этого пользователя). "
        "`q` ищет подстроку в заголовке и содержании, `date` ограничивает "
        "выдачу одним днём (UTC).\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт со списком обращений.",
)
async def get_web_claims(
    request: GetWebClaimsRequest,
    authorizer: ControllerAuthorizerDep,
    service: WebClaimServiceDep,
) -> GetWebClaimsResponse:
    """Выполнить команду ``getWebClaims.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return GetWebClaimsResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    claims = await service.load(request.data)
    return GetWebClaimsResponse(r=CommandResult.OK, data=claims)


@router.post(
    "/getWebClaimTypes.php",
    response_model=GetWebClaimTypesResponse,
    summary="Получить типы обращений",
    description=(
        "Возвращает справочник типов обращений пользователей.\n\n"
        "Перед выполнением команды проверяются учётные данные контроллера: "
        "`t`, `ct` и `reg`. При ошибке авторизации возвращается HTTP 200 с "
        '`r = "no auth"` или `r = "denied"`.'
    ),
    response_description="Конверт со справочником типов обращений.",
)
async def get_web_claim_types(
    request: GetWebClaimTypesRequest,
    authorizer: ControllerAuthorizerDep,
    service: WebClaimServiceDep,
) -> GetWebClaimTypesResponse:
    """Выполнить команду ``getWebClaimTypes.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        return GetWebClaimTypesResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )

    types = await service.load_types(request.data)
    return GetWebClaimTypesResponse(r=CommandResult.OK, data=types)


@router.post(
    "/getWebClaimImage.php",
    response_class=Response,
    summary="Получить картинку обращения",
    description=(
        "Возвращает бинарное содержимое картинки обращения. При ошибке "
        'авторизации возвращается JSON-конверт с `r = "no auth"` или '
        '`r = "denied"`; если картинка не найдена — HTTP 404.'
    ),
    responses={
        200: {
            "description": "Бинарное содержимое картинки.",
            "content": {
                "image/png": {
                    "schema": {"type": "string", "format": "binary"},
                }
            },
        },
        404: {"description": "Картинка не найдена."},
    },
)
async def get_web_claim_image(
    request: GetWebClaimImageRequest,
    authorizer: ControllerAuthorizerDep,
    service: WebClaimServiceDep,
) -> Response:
    """Выполнить команду ``getWebClaimImage.php``."""

    failure = authorizer.authorize(
        token=request.t,
        controller_id=request.ct,
        region_id=request.reg,
    )
    if failure is not None:
        error = CommandErrorResponse(
            r=failure.reason,
            reason=failure.code,
            message=failure.message,
        )
        return JSONResponse(content=error.model_dump(mode="json"))

    image = await service.get_image(request.data)
    if image is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Картинка не найдена.",
        )
    return Response(content=image.data, media_type=image.content_type)
