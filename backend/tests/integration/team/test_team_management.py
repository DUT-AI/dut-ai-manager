"""US4: team management enriched through UserQueryPort and TeamQueryPort."""

from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine

from app.team.contracts import TeamQueryPort
from app.team.infrastructure.query_port import SqlTeamQueryPort
from app.user.infrastructure.model import UserModel


def _create_user(client, *, name: str, email: str, phone: str) -> int:
    response = client.post(
        "/api/v1/users",
        json={"name": name, "email": email, "phone_number": phone},
    )
    assert response.status_code == 200, response.text
    return int(response.json()["data"]["id"])


def _query_team_port(user_id: int, database_url) -> dict[str, object]:
    """Exercise the public TeamQueryPort against the isolated database."""

    async def _run() -> dict[str, object]:
        engine = create_async_engine(database_url)
        try:
            from sqlalchemy.ext.asyncio import AsyncSession

            async with AsyncSession(engine) as session:
                port: TeamQueryPort = SqlTeamQueryPort(session)
                team_ids = await port.get_user_team_ids(user_id)
                summaries = await port.get_teams_by_ids(team_ids)
                first = (
                    await port.get_team(team_ids[0]) if team_ids else None
                )
                return {
                    "team_ids": team_ids,
                    "team_names": {
                        tid: summary.team_name
                        for tid, summary in summaries.items()
                    },
                    "first": first,
                }
        finally:
            await engine.dispose()

    return asyncio.run(_run())


def test_team_crud_enrichment_and_query_port(
    client, admin_tokens, sync_session_factory, isolated_database
) -> None:
    headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}
    first_id = _create_user(
        client,
        name="Team Member One",
        email="team.one@example.com",
        phone="0967890123",
    )
    second_id = _create_user(
        client,
        name="Team Member Two",
        email="team.two@example.com",
        phone="0978901234",
    )

    created = client.post(
        "/api/v1/teams",
        json={"team_name": "Team Alpha", "member_ids": [second_id, first_id]},
        headers=headers,
    )
    assert created.status_code == 200, created.text
    team = created.json()["data"]
    team_id = int(team["id"])
    assert team["team_name"] == "Team Alpha"
    assert team["member_count"] == 2
    assert [member["user_id"] for member in team["members"]] == sorted(
        [first_id, second_id]
    )
    by_id = {member["user_id"]: member for member in team["members"]}
    assert by_id[first_id]["user_name"] == "Team Member One"
    assert by_id[first_id]["email"] == "team.one@example.com"
    assert by_id[second_id]["user_name"] == "Team Member Two"

    duplicate = client.post(
        "/api/v1/teams",
        json={"team_name": "Team Alpha"},
        headers=headers,
    )
    assert duplicate.status_code == 409, duplicate.text

    invalid_member = client.post(
        "/api/v1/teams",
        json={"team_name": "Team Invalid", "member_ids": [999999]},
        headers=headers,
    )
    assert invalid_member.status_code == 400, invalid_member.text

    listed = client.get("/api/v1/teams", headers=headers)
    assert listed.status_code == 200, listed.text
    listed_data = listed.json()["data"]
    assert listed_data[0]["id"] == team_id
    assert listed_data[0]["member_count"] == 2
    assert listed_data[0]["members"][0]["user_name"] == "Team Member One"

    options = client.get("/api/v1/teams/options", headers=headers)
    assert options.status_code == 200, options.text
    assert options.json()["data"] == [
        {"id": team_id, "name": "Team Alpha"}
    ]

    detail = client.get(f"/api/v1/teams/{team_id}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["member_count"] == 2

    updated = client.put(
        f"/api/v1/teams/{team_id}",
        json={"team_name": "Team Beta", "member_ids": [second_id]},
        headers=headers,
    )
    assert updated.status_code == 200, updated.text
    updated_team = updated.json()["data"]
    assert updated_team["team_name"] == "Team Beta"
    assert updated_team["member_count"] == 1
    assert [
        member["user_id"] for member in updated_team["members"]
    ] == [second_id]

    port_result = _query_team_port(second_id, isolated_database["url"])
    assert port_result["team_ids"] == [team_id]
    assert port_result["team_names"] == {team_id: "Team Beta"}
    first_summary = port_result["first"]
    assert first_summary is not None
    assert first_summary.member_ids == (second_id,)
    assert _query_team_port(first_id, isolated_database["url"])["team_ids"] == []

    with sync_session_factory() as session:
        stored = session.scalars(
            select(UserModel.email).where(UserModel.id == second_id)
        ).one()
        assert stored == "team.two@example.com"

    deleted = client.delete(f"/api/v1/teams/{team_id}", headers=headers)
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["data"] is True

    missing = client.get(f"/api/v1/teams/{team_id}", headers=headers)
    assert missing.status_code == 404, missing.text

    missing_update = client.put(
        f"/api/v1/teams/{team_id}",
        json={"team_name": "Gone"},
        headers=headers,
    )
    assert missing_update.status_code == 404, missing_update.text


def test_team_endpoints_require_permission(client) -> None:
    response = client.get("/api/v1/teams")
    assert response.status_code == 401, response.text
