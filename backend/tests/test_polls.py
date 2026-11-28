"""Тесты команд опросов портала.

Покрывают команды ``getPolls.php``, ``getPollById.php``, ``addPollAnswer.php``,
``getPollStatisticsById.php`` и их REST-аналоги.
"""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.poll import Poll, PollOption, PollQuestion
from tests.builders import build_transport_command

pytestmark = pytest.mark.anyio

LIST_ENDPOINT = "/getPolls.php"
BY_ID_ENDPOINT = "/getPollById.php"
ANSWER_ENDPOINT = "/addPollAnswer.php"
STATISTICS_ENDPOINT = "/getPollStatisticsById.php"

REST_LIST_ENDPOINT = "/api/v1/polls"
REST_ITEM_ENDPOINT = "/api/v1/polls/{poll_id}"
REST_STATISTICS_ENDPOINT = "/api/v1/polls/{poll_id}/statistics"
REST_ANSWER_ENDPOINT = "/api/v1/polls/{poll_id}/answers"


@pytest.fixture
async def poll(session: AsyncSession) -> Poll:
    """Добавить опрос с двумя вопросами и вариантами ответа."""

    item = Poll(title="Оценка сервиса", content="Расскажите о поездке")
    first = PollQuestion(text="Как часто вы ездите?", order=1)
    first.options.extend(
        [
            PollOption(text="Каждый день", order=1),
            PollOption(text="Раз в неделю", order=2),
        ]
    )
    second = PollQuestion(text="Удобно ли расписание?", order=2)
    second.options.extend(
        [
            PollOption(text="Да", order=1),
            PollOption(text="Нет", order=2),
        ]
    )
    item.questions.extend([first, second])
    session.add(item)
    await session.commit()
    return item


def _option_id(poll: Poll, question_index: int, option_index: int) -> int:
    """Вернуть идентификатор варианта ответа из фикстуры."""

    return poll.questions[question_index].options[option_index].id


async def test_get_polls_lists_items(client: AsyncClient, poll: Poll) -> None:
    response = await client.post(LIST_ENDPOINT, json=build_transport_command("getPolls.php"))

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert [item["id"] for item in body["data"]] == [poll.id]
    assert body["data"][0]["title"] == "Оценка сервиса"


async def test_get_poll_by_id_returns_questions(client: AsyncClient, poll: Poll) -> None:
    response = await client.post(
        BY_ID_ENDPOINT,
        json=build_transport_command("getPollById.php", {"pollId": poll.id}),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    data = body["data"]
    assert data["title"] == "Оценка сервиса"
    assert [question["order"] for question in data["questions"]] == [1, 2]
    assert data["questions"][0]["text"] == "Как часто вы ездите?"
    assert [option["order"] for option in data["questions"][0]["options"]] == [1, 2]


async def test_get_poll_by_unknown_id_returns_empty(client: AsyncClient) -> None:
    response = await client.post(
        BY_ID_ENDPOINT,
        json=build_transport_command("getPollById.php", {"pollId": 9999}),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"] is None


async def test_add_poll_answer_saves_and_counts(client: AsyncClient, poll: Poll) -> None:
    response = await client.post(
        ANSWER_ENDPOINT,
        json=build_transport_command(
            "addPollAnswer.php",
            {
                "wuid": 1,
                "pollId": poll.id,
                "answers": [
                    {"questionId": poll.questions[0].id, "optionId": _option_id(poll, 0, 0)},
                    {"questionId": poll.questions[1].id, "optionId": _option_id(poll, 1, 1)},
                ],
            },
        ),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"]["result"] == "ok"
    statistics = body["data"]["statistics"]
    assert statistics["totalUsers"] == 1
    first = next(
        item for item in statistics["answers"] if item["questionId"] == poll.questions[0].id
    )
    assert first["statistics"] == [{"optionId": _option_id(poll, 0, 0), "count": 1}]


async def test_add_poll_answer_twice_reports_already_answered(
    client: AsyncClient,
    poll: Poll,
) -> None:
    payload = build_transport_command(
        "addPollAnswer.php",
        {
            "wuid": 1,
            "pollId": poll.id,
            "answers": [{"questionId": poll.questions[0].id, "optionId": _option_id(poll, 0, 0)}],
        },
    )
    first = await client.post(ANSWER_ENDPOINT, json=payload)
    second = await client.post(ANSWER_ENDPOINT, json=payload)

    assert first.json()["data"]["result"] == "ok"
    assert second.json()["data"]["result"] == "already answered"
    assert second.json()["data"]["statistics"]["totalUsers"] == 1


async def test_add_poll_answer_for_unknown_poll_fails(client: AsyncClient) -> None:
    response = await client.post(
        ANSWER_ENDPOINT,
        json=build_transport_command(
            "addPollAnswer.php",
            {"wuid": 1, "pollId": 9999, "answers": [{"questionId": 1, "optionId": 1}]},
        ),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "fail"
    assert body["reason"] == "not_found"


async def test_get_poll_statistics(client: AsyncClient, poll: Poll) -> None:
    await client.post(
        ANSWER_ENDPOINT,
        json=build_transport_command(
            "addPollAnswer.php",
            {
                "wuid": 1,
                "pollId": poll.id,
                "answers": [
                    {"questionId": poll.questions[0].id, "optionId": _option_id(poll, 0, 1)}
                ],
            },
        ),
    )

    response = await client.post(
        STATISTICS_ENDPOINT,
        json=build_transport_command(
            "getPollStatisticsById.php",
            {"wuid": 1, "pollId": poll.id},
        ),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "ok"
    assert body["data"]["totalUsers"] == 1
    assert body["data"]["answers"][0]["statistics"] == [
        {"optionId": _option_id(poll, 0, 1), "count": 1}
    ]


async def test_get_poll_statistics_for_unknown_poll_fails(client: AsyncClient) -> None:
    response = await client.post(
        STATISTICS_ENDPOINT,
        json=build_transport_command(
            "getPollStatisticsById.php",
            {"pollId": 9999},
        ),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == "fail"
    assert body["reason"] == "not_found"


@pytest.mark.parametrize(
    ("endpoint", "command", "data"),
    [
        (LIST_ENDPOINT, "getPolls.php", {}),
        (BY_ID_ENDPOINT, "getPollById.php", {"pollId": 1}),
        (STATISTICS_ENDPOINT, "getPollStatisticsById.php", {"pollId": 1}),
    ],
)
@pytest.mark.parametrize(
    ("overrides", "result", "reason"),
    [
        ({"t": "invalid"}, "no auth", "invalid_token"),
        ({"ct": 23}, "denied", "unknown_controller"),
        ({"reg": 1}, "denied", "unknown_region"),
    ],
)
async def test_poll_commands_reject_invalid_credentials(
    client: AsyncClient,
    endpoint: str,
    command: str,
    data: dict[str, Any],
    overrides: dict[str, Any],
    result: str,
    reason: str,
) -> None:
    response = await client.post(
        endpoint,
        json=build_transport_command(command, data, **overrides),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["r"] == result
    assert body["reason"] == reason


async def test_rest_lists_polls(client: AsyncClient, poll: Poll) -> None:
    response = await client.get(REST_LIST_ENDPOINT)

    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == ["Оценка сервиса"]


async def test_rest_poll_item(client: AsyncClient, poll: Poll) -> None:
    response = await client.get(REST_ITEM_ENDPOINT.format(poll_id=poll.id))

    assert response.status_code == 200
    assert response.json()["questions"][0]["text"] == "Как часто вы ездите?"


async def test_rest_poll_item_returns_404(client: AsyncClient) -> None:
    response = await client.get(REST_ITEM_ENDPOINT.format(poll_id=9999))

    assert response.status_code == 404
    assert response.json()["detail"] == "Опрос не найден."


async def test_rest_poll_answer(client: AsyncClient, poll: Poll) -> None:
    response = await client.post(
        REST_ANSWER_ENDPOINT.format(poll_id=poll.id),
        json={
            "wuid": 5,
            "answers": [
                {"questionId": poll.questions[1].id, "optionId": _option_id(poll, 1, 0)},
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["result"] == "ok"
    assert response.json()["statistics"]["totalUsers"] == 1


async def test_rest_poll_statistics(client: AsyncClient, poll: Poll) -> None:
    await client.post(
        REST_ANSWER_ENDPOINT.format(poll_id=poll.id),
        json={
            "wuid": 5,
            "answers": [
                {"questionId": poll.questions[0].id, "optionId": _option_id(poll, 0, 0)},
            ],
        },
    )

    response = await client.get(REST_STATISTICS_ENDPOINT.format(poll_id=poll.id))

    assert response.status_code == 200
    assert response.json()["totalUsers"] == 1


async def test_rest_poll_statistics_returns_404(client: AsyncClient) -> None:
    response = await client.get(REST_STATISTICS_ENDPOINT.format(poll_id=9999))

    assert response.status_code == 404


async def test_openapi_documents_polls(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]

    for path in (LIST_ENDPOINT, BY_ID_ENDPOINT, ANSWER_ENDPOINT, STATISTICS_ENDPOINT):
        assert path in paths
        assert "post" in paths[path]
        assert f"/api/v1{path}" in paths

    assert paths[LIST_ENDPOINT]["post"]["tags"] == ["Protocol: Polls"]
    assert paths[LIST_ENDPOINT]["post"]["summary"] == "Получить список опросов"

    assert REST_LIST_ENDPOINT in paths
    assert paths[REST_LIST_ENDPOINT]["get"]["tags"] == ["REST API: Polls"]
    assert REST_ANSWER_ENDPOINT in paths
    assert paths[REST_ANSWER_ENDPOINT]["post"]["tags"] == ["REST API: Polls"]
