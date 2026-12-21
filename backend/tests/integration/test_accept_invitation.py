from datetime import datetime, timezone

import pytest
from sqlalchemy import select

import app.domain.invitations as invitations_domain
from app.infra.models import Invitation, TripMember, User

INV_URL = "/api/v1/trips/trip_kazan/invitations"
ACCEPT_URL = "/api/v1/invitations/{token}/accept"


@pytest.fixture(autouse=True)
def reset_rate_limit():
    invitations_domain.reset_rate_limits()
    yield
    invitations_domain.reset_rate_limits()


def issue(client) -> str:
    response = client.post(INV_URL)
    assert response.status_code == 201, response.text
    return response.json()["token"]


def members_of(db, user_id: str) -> list[TripMember]:
    db.expire_all()
    return list(
        db.scalars(
            select(TripMember).where(
                TripMember.trip_id == "trip_kazan",
                TripMember.user_id == user_id,
            )
        ).all()
    )


def test_new_user_accepts(client, db, seeded, current_user):
    token = issue(client)
    current_user["id"] = "gleb"

    response = client.post(ACCEPT_URL.format(token=token))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["trip_id"] == "trip_kazan"
    assert body["role"] == "member"
    assert len(members_of(db, "gleb")) == 1


def test_repeat_accept_is_idempotent(client, db, seeded, current_user):
    token = issue(client)
    current_user["id"] = "gleb"

    first = client.post(ACCEPT_URL.format(token=token))
    second = client.post(ACCEPT_URL.format(token=token))

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["member_id"] == second.json()["member_id"]
    assert len(members_of(db, "gleb")) == 1


def test_revoked_link_is_rejected(client, seeded, current_user):
    token = issue(client)
    client.delete("/api/v1/trips/trip_kazan/invitations/current")
    current_user["id"] = "gleb"

    response = client.post(ACCEPT_URL.format(token=token))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_expired_link_is_rejected(client, db, seeded, current_user):
    db.add(
        Invitation(
            id="inv_expired",
            trip_id="trip_kazan",
            token_hash=invitations_domain.hash_token("expired-token"),
            status="active",
            created_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
            expires_at=datetime(2020, 1, 8, tzinfo=timezone.utc),
        )
    )
    db.commit()
    current_user["id"] = "gleb"

    response = client.post(ACCEPT_URL.format(token="expired-token"))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_unknown_token_is_rejected(client, seeded, current_user):
    current_user["id"] = "gleb"

    response = client.post(ACCEPT_URL.format(token="unknown-token"))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_member_limit_returns_422(client, db, seeded, current_user):
    for index in range(4, 9):
        db.add(User(id=f"u{index}", name=f"U{index}"))
        db.add(
            TripMember(
                id=f"m{index}",
                trip_id="trip_kazan",
                user_id=f"u{index}",
                role="member",
            )
        )
    db.commit()

    token = issue(client)
    current_user["id"] = "gleb"

    response = client.post(ACCEPT_URL.format(token=token))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "limit_exceeded"
    assert members_of(db, "gleb") == []


def test_rate_limit_returns_429(client, seeded, current_user):
    token = issue(client)
    current_user["id"] = "gleb"

    codes = [
        client.post(ACCEPT_URL.format(token=token)).status_code for _ in range(11)
    ]

    assert codes[:10] == [200] * 10
    assert codes[10] == 429
