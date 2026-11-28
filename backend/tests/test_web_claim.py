"""Тесты команд и REST-ресурсов оценки обращений пользователей."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.web_claim import WebClaimVote
from tests.builders import build_command

pytestmark = pytest.mark.anyio

LIKE_ENDPOINT = "/likeWebClaim.php"
DISLIKE_ENDPOINT = "/dislikeWebClaim.php"
REST_LIKE_ENDPOINT = "/api/v1/web-claims/{web_claim_id}/like"
REST_DISLIKE_ENDPOINT = "/api/v1/web-claims/{web_claim_id}/dislike"


async def test_like_creates_vote(client: AsyncClient) -> None:
    response = await client.post(
        LIKE_ENDPOINT,
        json=build_command("likeWebClaim.php", {"wuid": 1, "webClaimId": 10}),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert payload["data"] == {
        "webClaimId": 10,
        "likes": 1,
        "dislikes": 0,
        "value": 1,
    }


async def test_dislike_creates_vote(client: AsyncClient) -> None:
    response = await client.post(
        DISLIKE_ENDPOINT,
        json=build_command("dislikeWebClaim.php", {"wuid": 1, "webClaimId": 10}),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == "ok"
    assert payload["data"] == {
        "webClaimId": 10,
        "likes": 0,
        "dislikes": 1,
        "value": -1,
    }


async def test_repeated_like_is_idempotent(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    body = build_command("likeWebClaim.php", {"wuid": 1, "webClaimId": 10})
    await client.post(LIKE_ENDPOINT, json=body)
    response = await client.post(LIKE_ENDPOINT, json=body)

    assert response.json()["data"]["likes"] == 1

    votes = (await session.scalars(select(WebClaimVote))).all()
    assert len(votes) == 1
    assert votes[0].value == 1


async def test_repeated_dislike_is_idempotent(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    body = build_command("dislikeWebClaim.php", {"wuid": 1, "webClaimId": 10})
    await client.post(DISLIKE_ENDPOINT, json=body)
    response = await client.post(DISLIKE_ENDPOINT, json=body)

    assert response.json()["data"]["dislikes"] == 1

    votes = (await session.scalars(select(WebClaimVote))).all()
    assert len(votes) == 1
    assert votes[0].value == -1


async def test_switching_vote_replaces_previous(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    await client.post(
        LIKE_ENDPOINT,
        json=build_command("likeWebClaim.php", {"wuid": 1, "webClaimId": 10}),
    )
    response = await client.post(
        DISLIKE_ENDPOINT,
        json=build_command("dislikeWebClaim.php", {"wuid": 1, "webClaimId": 10}),
    )

    assert response.json()["data"] == {
        "webClaimId": 10,
        "likes": 0,
        "dislikes": 1,
        "value": -1,
    }

    votes = (await session.scalars(select(WebClaimVote))).all()
    assert len(votes) == 1
    assert votes[0].value == -1


async def test_aggregates_votes_of_different_users(
    client: AsyncClient,
    session: AsyncSession,
) -> None:
    for wuid in (1, 2):
        await client.post(
            LIKE_ENDPOINT,
            json=build_command("likeWebClaim.php", {"wuid": wuid, "webClaimId": 10}),
        )
    response = await client.post(
        DISLIKE_ENDPOINT,
        json=build_command("dislikeWebClaim.php", {"wuid": 3, "webClaimId": 10}),
    )

    assert response.json()["data"] == {
        "webClaimId": 10,
        "likes": 2,
        "dislikes": 1,
        "value": -1,
    }

    votes = (await session.scalars(select(WebClaimVote))).all()
    assert len(votes) == 3


async def test_votes_of_different_claims_are_separate(client: AsyncClient) -> None:
    await client.post(
        LIKE_ENDPOINT,
        json=build_command("likeWebClaim.php", {"wuid": 1, "webClaimId": 10}),
    )
    response = await client.post(
        LIKE_ENDPOINT,
        json=build_command("likeWebClaim.php", {"wuid": 1, "webClaimId": 20}),
    )

    assert response.json()["data"] == {
        "webClaimId": 20,
        "likes": 1,
        "dislikes": 0,
        "value": 1,
    }


async def test_versioned_command_path_is_available(client: AsyncClient) -> None:
    response = await client.post(
        f"/api/v1{LIKE_ENDPOINT}",
        json=build_command("likeWebClaim.php", {"wuid": 1, "webClaimId": 10}),
    )

    assert response.status_code == 200
    assert response.json()["data"]["likes"] == 1


@pytest.mark.parametrize(
    ("endpoint", "command"),
    [
        pytest.param(LIKE_ENDPOINT, "likeWebClaim.php", id="like"),
        pytest.param(DISLIKE_ENDPOINT, "dislikeWebClaim.php", id="dislike"),
    ],
)
@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": 26}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_rejects_invalid_credentials(
    client: AsyncClient,
    endpoint: str,
    command: str,
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        endpoint,
        json=build_command(command, {"wuid": 1, "webClaimId": 10}, **overrides),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["r"] == result
    assert payload["reason"] == reason
    assert payload["data"] is None


@pytest.mark.parametrize(
    ("endpoint", "body"),
    [
        pytest.param(
            LIKE_ENDPOINT,
            build_command("likeWebClaim.php", {"webClaimId": 10}),
            id="like-missing-wuid",
        ),
        pytest.param(
            LIKE_ENDPOINT,
            build_command("likeWebClaim.php", {"wuid": 1}),
            id="like-missing-claim-id",
        ),
        pytest.param(
            DISLIKE_ENDPOINT,
            build_command("dislikeWebClaim.php", {"webClaimId": 10}),
            id="dislike-missing-wuid",
        ),
        pytest.param(
            DISLIKE_ENDPOINT,
            build_command("dislikeWebClaim.php", {"wuid": 1}),
            id="dislike-missing-claim-id",
        ),
        pytest.param(
            LIKE_ENDPOINT,
            build_command("unknownCommand", {"wuid": 1, "webClaimId": 10}),
            id="unknown-command",
        ),
        pytest.param(
            LIKE_ENDPOINT,
            build_command("dislikeWebClaim.php", {"wuid": 1, "webClaimId": 10}),
            id="mismatched-command",
        ),
        pytest.param(
            LIKE_ENDPOINT,
            {"ct": 23, "cd": "likeWebClaim.php", "reg": 86002, "data": {}},
            id="missing-token",
        ),
        pytest.param(
            LIKE_ENDPOINT,
            {"t": "t", "ct": 23, "cd": "likeWebClaim.php", "reg": 86002},
            id="missing-data",
        ),
    ],
)
async def test_rejects_invalid_payload(
    client: AsyncClient,
    endpoint: str,
    body: dict[str, Any],
) -> None:
    response = await client.post(endpoint, json=body)

    assert response.status_code == 422


async def test_rest_like_creates_vote(client: AsyncClient) -> None:
    response = await client.post(
        REST_LIKE_ENDPOINT.format(web_claim_id=10),
        params={"wuid": 1},
    )

    assert response.status_code == 200
    assert response.json() == {
        "webClaimId": 10,
        "likes": 1,
        "dislikes": 0,
        "value": 1,
    }


async def test_rest_dislike_creates_vote(client: AsyncClient) -> None:
    response = await client.post(
        REST_DISLIKE_ENDPOINT.format(web_claim_id=10),
        params={"wuid": 1},
    )

    assert response.status_code == 200
    assert response.json()["value"] == -1
    assert response.json()["dislikes"] == 1


async def test_rest_requires_wuid(client: AsyncClient) -> None:
    response = await client.post(REST_LIKE_ENDPOINT.format(web_claim_id=10))

    assert response.status_code == 422


@pytest.mark.parametrize(
    "wuid",
    [
        pytest.param("x", id="non-integer"),
        pytest.param("", id="empty"),
    ],
)
async def test_rest_rejects_invalid_wuid(client: AsyncClient, wuid: str) -> None:
    response = await client.post(
        REST_LIKE_ENDPOINT.format(web_claim_id=10),
        params={"wuid": wuid},
    )

    assert response.status_code == 422


async def test_openapi_documents_web_claim_paths(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (
        LIKE_ENDPOINT,
        DISLIKE_ENDPOINT,
        f"/api/v1{LIKE_ENDPOINT}",
        f"/api/v1{DISLIKE_ENDPOINT}",
    ):
        assert path in paths
        assert "post" in paths[path]

    assert REST_LIKE_ENDPOINT in paths
    assert REST_DISLIKE_ENDPOINT in paths


async def test_openapi_separates_protocol_and_rest_tags(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    assert paths[LIKE_ENDPOINT]["post"]["tags"] == ["Protocol: Web claims"]
    assert paths[LIKE_ENDPOINT]["post"]["summary"] == "Добавить оценку «за» для обращения"
    assert paths[DISLIKE_ENDPOINT]["post"]["tags"] == ["Protocol: Web claims"]

    assert paths[REST_LIKE_ENDPOINT]["post"]["tags"] == ["REST API: Web claims"]
    assert paths[REST_LIKE_ENDPOINT]["post"]["summary"] == (
        "Добавить оценку «за» для обращения (REST)"
    )
    assert paths[REST_DISLIKE_ENDPOINT]["post"]["tags"] == ["REST API: Web claims"]

    # Протокольные команды и REST-ресурсы остальных разделов тоже разнесены
    # по разным категориям Swagger.
    assert paths["/loadSystemWindows"]["post"]["tags"] == ["Protocol: System windows"]
    assert paths["/api/v1/system-windows"]["get"]["tags"] == ["REST API: System windows"]
    assert paths["/getAddressByPosition"]["post"]["tags"] == ["Protocol: Address"]
    assert paths["/api/v1/addresses/nearest"]["get"]["tags"] == ["REST API: Address"]
    assert paths["/getRoutes.php"]["post"]["tags"] == ["Protocol: Transport portal"]
    assert paths["/api/v1/routes"]["get"]["tags"] == ["REST API: Transport portal"]
