"""Тесты команд работы с обращениями пользователей."""

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.web_claim import (
    WebClaim,
    WebClaimImage,
    WebClaimStatus,
    WebClaimType,
    WebClaimVote,
)
from tests.builders import CONTROLLER_ID, REGION_ID, TOKEN, build_command

pytestmark = pytest.mark.anyio

ADD_ENDPOINT = "/addWebClaim.php"
LIST_ENDPOINT = "/getWebClaims.php"
IMAGE_ENDPOINT = "/getWebClaimImage.php"

REST_CLAIMS_ENDPOINT = "/api/v1/web-claims"
REST_TYPES_ENDPOINT = "/api/v1/web-claim-types"
REST_IMAGES_ENDPOINT = "/api/v1/web-claim-images"

CLAIM_CREATED_AT = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)
IMAGE_BYTES = b"\x89PNG\r\n\x1a\nfake-image"


@pytest.fixture
async def claim_type(session: AsyncSession) -> WebClaimType:
    """Добавить тип обращения."""

    item = WebClaimType(name="ДТП")
    session.add(item)
    await session.commit()
    return item


@pytest.fixture
async def claim_status(session: AsyncSession) -> WebClaimStatus:
    """Добавить статус обращения."""

    item = WebClaimStatus(name="Новое")
    session.add(item)
    await session.commit()
    return item


@pytest.fixture
async def claims(
    session: AsyncSession,
    claim_type: WebClaimType,
    claim_status: WebClaimStatus,
) -> list[WebClaim]:
    """Добавить два обращения, картинку и голоса."""

    first = WebClaim(
        title="Яма на дороге",
        content="Огромная яма на перекрёстке",
        contact_email="user@example.com",
        wuid=1,
        type_id=claim_type.id,
        status_id=claim_status.id,
        lat=61.00417,
        lng=69.00194,
        response=None,
        created_at=CLAIM_CREATED_AT,
    )
    first.images.append(
        WebClaimImage(file_name="photo.png", content_type="image/png", data=IMAGE_BYTES)
    )
    second = WebClaim(
        title="Road repair",
        content="Works in progress",
        contact_email=None,
        wuid=2,
        type_id=claim_type.id,
        status_id=None,
        lat=61.005,
        lng=69.002,
        response="Принято в работу",
        created_at=datetime(2026, 11, 27, 9, 30, tzinfo=UTC),
    )
    session.add_all([first, second])
    await session.commit()

    session.add_all(
        [
            WebClaimVote(wuid=1, web_claim_id=first.id, value=1),
            WebClaimVote(wuid=2, web_claim_id=first.id, value=-1),
            WebClaimVote(wuid=1, web_claim_id=second.id, value=1),
        ]
    )
    await session.commit()
    return [first, second]


def _form(**overrides: str) -> dict[str, str]:
    """Собрать поля multipart-формы команды ``addWebClaim.php``."""

    form = {
        "t": TOKEN,
        "ct": str(CONTROLLER_ID),
        "cd": "addWebClaim.php",
        "reg": str(REGION_ID),
        "data.title": "Новое обращение",
        "data.content": "Описание проблемы",
        "data.contactEmail": "user@example.com",
        "data.wuid": "1",
        "data.typeId": "1",
        "data.lat": "61.0",
        "data.lng": "69.0",
    }
    form.update(overrides)
    return form


async def test_add_web_claim_with_images(
    client: AsyncClient,
    session: AsyncSession,
    claim_type: WebClaimType,
) -> None:
    response = await client.post(
        ADD_ENDPOINT,
        data=_form(**{"data.typeId": str(claim_type.id)}),
        files=[("data.images", ("photo.png", IMAGE_BYTES, "image/png"))],
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    claim_id = payload["data"]
    assert isinstance(claim_id, int)

    claim = await session.get(WebClaim, claim_id)
    assert claim is not None
    assert claim.title == "Новое обращение"
    assert claim.content == "Описание проблемы"
    assert claim.contact_email == "user@example.com"
    assert claim.wuid == 1
    assert claim.type_id == claim_type.id

    images = (await session.scalars(select(WebClaimImage))).all()
    assert len(images) == 1
    assert images[0].claim_id == claim_id
    assert images[0].data == IMAGE_BYTES
    assert images[0].content_type == "image/png"


async def test_add_web_claim_without_images(
    client: AsyncClient,
    session: AsyncSession,
    claim_type: WebClaimType,
) -> None:
    response = await client.post(
        ADD_ENDPOINT,
        data=_form(**{"data.typeId": str(claim_type.id)}),
    )

    assert response.status_code == 200
    assert response.json()["r"] == "ok"
    assert (await session.scalars(select(WebClaimImage))).all() == []


async def test_add_web_claim_versioned_path(
    client: AsyncClient,
    claim_type: WebClaimType,
) -> None:
    response = await client.post(
        f"/api/v1{ADD_ENDPOINT}",
        data=_form(**{"data.typeId": str(claim_type.id)}),
    )

    assert response.status_code == 200
    assert response.json()["r"] == "ok"


@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": "26"}, "denied", "unknown_controller"),
        ({"reg": "1"}, "denied", "unknown_region"),
    ],
)
async def test_add_web_claim_rejects_invalid_credentials(
    client: AsyncClient,
    claim_type: WebClaimType,
    overrides: dict[str, str],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        ADD_ENDPOINT,
        data=_form(**{"data.typeId": str(claim_type.id), **overrides}),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == result
    assert payload["reason"] == reason
    assert payload["data"] is None


@pytest.mark.parametrize(
    "form",
    [
        pytest.param(_form(**{"data.title": ""}), id="empty-title"),
        pytest.param(_form(**{"data.typeId": ""}), id="missing-type"),
        pytest.param(_form(**{"data.wuid": "x"}), id="invalid-wuid"),
        pytest.param(_form(**{"data.lat": "91"}), id="latitude-out-of-range"),
        pytest.param(_form(**{"cd": "unknownCommand"}), id="unknown-command"),
        pytest.param(
            {key: value for key, value in _form().items() if key != "data.lng"},
            id="missing-lng",
        ),
    ],
)
async def test_add_web_claim_rejects_invalid_payload(
    client: AsyncClient,
    form: dict[str, str],
) -> None:
    response = await client.post(ADD_ENDPOINT, data=form)

    assert response.status_code == 422


async def test_lists_web_claims(client: AsyncClient, claims: list[WebClaim]) -> None:
    response = await client.post(
        LIST_ENDPOINT,
        json=build_command("getWebClaims.php", {"wuid": 1}),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert [item["id"] for item in payload["data"]] == [claims[0].id, claims[1].id]

    first = payload["data"][0]
    assert first["title"] == "Яма на дороге"
    assert first["content"] == "Огромная яма на перекрёстке"
    assert first["creationTimeUtc"].startswith("2026-11-28T10:00:00")
    assert first["response"] is None
    assert first["lat"] == 61.00417
    assert first["lng"] == 69.00194
    assert first["type"]["name"] == "ДТП"
    assert first["status"]["name"] == "Новое"
    assert first["like"] is True
    assert first["totalLikes"] == 1
    assert first["totalDislikes"] == 1
    assert first["imageIds"] == [claims[0].images[0].id]

    second = payload["data"][1]
    assert second["title"] == "Road repair"
    assert second["response"] == "Принято в работу"
    assert second["status"] is None
    assert second["like"] is True
    assert second["totalLikes"] == 1
    assert second["totalDislikes"] == 0
    assert second["imageIds"] == []


async def test_like_depends_on_requesting_user(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.post(
        LIST_ENDPOINT,
        json=build_command("getWebClaims.php", {"wuid": 2}),
    )

    payload = response.json()
    likes_by_id = {item["id"]: item["like"] for item in payload["data"]}
    assert likes_by_id[claims[0].id] is False
    assert likes_by_id[claims[1].id] is False


async def test_unknown_user_has_no_likes(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.post(
        LIST_ENDPOINT,
        json=build_command("getWebClaims.php", {"wuid": 999}),
    )

    payload = response.json()
    assert all(item["like"] is False for item in payload["data"])
    assert all(item["totalLikes"] >= 0 for item in payload["data"])


async def test_filters_claims_by_query(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.post(
        LIST_ENDPOINT,
        json=build_command("getWebClaims.php", {"wuid": 1, "q": "Road"}),
    )

    payload = response.json()
    assert [item["title"] for item in payload["data"]] == ["Road repair"]


async def test_filters_claims_by_date(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.post(
        LIST_ENDPOINT,
        json=build_command("getWebClaims.php", {"wuid": 1, "date": "2026-11-27"}),
    )

    payload = response.json()
    assert [item["title"] for item in payload["data"]] == ["Road repair"]


async def test_filters_claims_by_unknown_date(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.post(
        LIST_ENDPOINT,
        json=build_command("getWebClaims.php", {"wuid": 1, "date": "2020-01-01"}),
    )

    payload = response.json()
    assert payload["r"] == "ok"
    assert payload["data"] == []


async def test_lists_claims_versioned_path(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.post(
        f"/api/v1{LIST_ENDPOINT}",
        json=build_command("getWebClaims.php", {"wuid": 1}),
    )

    assert response.status_code == 200
    assert len(response.json()["data"]) == 2


@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": 26}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_lists_claims_rejects_invalid_credentials(
    client: AsyncClient,
    claims: list[WebClaim],
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        LIST_ENDPOINT,
        json=build_command("getWebClaims.php", {"wuid": 1}, **overrides),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == result
    assert payload["reason"] == reason
    assert payload["data"] is None


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            build_command("getWebClaims.php", {}),
            id="missing-wuid",
        ),
        pytest.param(
            build_command("getWebClaims.php", {"wuid": 1, "date": "not-a-date"}),
            id="invalid-date",
        ),
        pytest.param(
            build_command("unknownCommand", {"wuid": 1}),
            id="unknown-command",
        ),
        pytest.param(
            {"ct": 23, "cd": "getWebClaims.php", "reg": 86002, "data": {"wuid": 1}},
            id="missing-token",
        ),
    ],
)
async def test_lists_claims_rejects_invalid_payload(
    client: AsyncClient,
    claims: list[WebClaim],
    body: dict[str, Any],
) -> None:
    response = await client.post(LIST_ENDPOINT, json=body)

    assert response.status_code == 422


async def test_returns_claim_image(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    image_id = claims[0].images[0].id
    response = await client.post(
        IMAGE_ENDPOINT,
        json=build_command("getWebClaimImage.php", {"imageId": image_id}),
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == IMAGE_BYTES


async def test_returns_404_for_unknown_image(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.post(
        IMAGE_ENDPOINT,
        json=build_command("getWebClaimImage.php", {"imageId": 9999}),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Картинка не найдена."


async def test_image_returns_envelope_on_auth_failure(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    image_id = claims[0].images[0].id
    response = await client.post(
        IMAGE_ENDPOINT,
        json=build_command("getWebClaimImage.php", {"imageId": image_id}, t="invalid"),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "no auth"
    assert payload["reason"] == "invalid_token"


async def test_image_rejects_invalid_payload(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.post(
        IMAGE_ENDPOINT,
        json=build_command("getWebClaimImage.php", {}),
    )

    assert response.status_code == 422


async def test_openapi_documents_claims_paths(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (
        ADD_ENDPOINT,
        LIST_ENDPOINT,
        IMAGE_ENDPOINT,
        f"/api/v1{ADD_ENDPOINT}",
        f"/api/v1{LIST_ENDPOINT}",
        f"/api/v1{IMAGE_ENDPOINT}",
    ):
        assert path in paths
        assert "post" in paths[path]

    assert paths[ADD_ENDPOINT]["post"]["tags"] == ["Protocol: Web claims"]
    assert paths[LIST_ENDPOINT]["post"]["tags"] == ["Protocol: Web claims"]
    assert paths[IMAGE_ENDPOINT]["post"]["tags"] == ["Protocol: Web claims"]


async def test_rest_lists_web_claims(client: AsyncClient, claims: list[WebClaim]) -> None:
    response = await client.get(REST_CLAIMS_ENDPOINT, params={"wuid": 1})

    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body] == [claims[0].id, claims[1].id]
    assert body[0]["like"] is True
    assert body[0]["totalLikes"] == 1
    assert body[0]["totalDislikes"] == 1
    assert body[0]["type"]["name"] == "ДТП"
    assert body[0]["imageIds"] == [claims[0].images[0].id]


async def test_rest_lists_web_claims_filters(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.get(
        REST_CLAIMS_ENDPOINT,
        params={"wuid": 1, "q": "Road"},
    )

    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == ["Road repair"]


async def test_rest_lists_web_claims_requires_wuid(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.get(REST_CLAIMS_ENDPOINT)

    assert response.status_code == 422


async def test_rest_creates_web_claim_with_images(
    client: AsyncClient,
    session: AsyncSession,
    claim_type: WebClaimType,
) -> None:
    response = await client.post(
        REST_CLAIMS_ENDPOINT,
        data={
            "title": "Новое обращение",
            "content": "Описание проблемы",
            "contact_email": "user@example.com",
            "wuid": "1",
            "type_id": str(claim_type.id),
            "lat": "61.0",
            "lng": "69.0",
        },
        files=[("images", ("photo.png", IMAGE_BYTES, "image/png"))],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Новое обращение"
    assert body["content"] == "Описание проблемы"
    assert body["lat"] == 61.0
    assert body["lng"] == 69.0
    assert body["type"]["id"] == claim_type.id
    assert body["status"] is None
    assert body["like"] is False
    assert body["totalLikes"] == 0
    assert body["totalDislikes"] == 0
    assert len(body["imageIds"]) == 1

    claim = await session.get(WebClaim, body["id"])
    assert claim is not None
    assert claim.wuid == 1
    assert claim.contact_email == "user@example.com"


async def test_rest_creates_web_claim_without_images(
    client: AsyncClient,
    session: AsyncSession,
    claim_type: WebClaimType,
) -> None:
    response = await client.post(
        REST_CLAIMS_ENDPOINT,
        data={
            "title": "Без картинок",
            "wuid": "2",
            "type_id": str(claim_type.id),
            "lat": "61.0",
            "lng": "69.0",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["imageIds"] == []
    assert (await session.scalars(select(WebClaimImage))).all() == []


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(
            {"title": "", "wuid": "1", "type_id": "1", "lat": "61", "lng": "69"},
            id="empty-title",
        ),
        pytest.param(
            {"title": "Ок", "wuid": "1", "type_id": "1", "lat": "91", "lng": "69"},
            id="latitude-out-of-range",
        ),
        pytest.param(
            {"title": "Ок", "wuid": "1", "type_id": "1", "lng": "69"},
            id="missing-lat",
        ),
    ],
)
async def test_rest_create_web_claim_rejects_invalid_payload(
    client: AsyncClient,
    data: dict[str, str],
) -> None:
    response = await client.post(REST_CLAIMS_ENDPOINT, data=data)

    assert response.status_code == 422


async def test_rest_returns_claim_image(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    image_id = claims[0].images[0].id
    response = await client.get(f"{REST_IMAGES_ENDPOINT}/{image_id}")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == IMAGE_BYTES


async def test_rest_returns_404_for_unknown_image(
    client: AsyncClient,
    claims: list[WebClaim],
) -> None:
    response = await client.get(f"{REST_IMAGES_ENDPOINT}/9999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Картинка не найдена."


async def test_openapi_documents_rest_claim_paths(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    assert REST_CLAIMS_ENDPOINT in paths
    assert paths[REST_CLAIMS_ENDPOINT]["get"]["tags"] == ["REST API: Web claims"]
    assert paths[REST_CLAIMS_ENDPOINT]["post"]["tags"] == ["REST API: Web claims"]
    assert paths[REST_CLAIMS_ENDPOINT]["post"]["responses"]["201"]

    image_path = f"{REST_IMAGES_ENDPOINT}/{{image_id}}"
    assert image_path in paths
    assert paths[image_path]["get"]["tags"] == ["REST API: Web claims"]
    assert REST_TYPES_ENDPOINT in paths
    assert paths[REST_TYPES_ENDPOINT]["get"]["tags"] == ["REST API: Web claims"]
