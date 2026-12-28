from sqlalchemy import select

from app.infra.models import Invitation

INV_URL = "/api/v1/trips/trip_kazan/invitations"
CURRENT_URL = "/api/v1/trips/trip_kazan/invitations/current"


def active_invitations(db) -> list[Invitation]:
    db.expire_all()
    return list(
        db.scalars(
            select(Invitation).where(
                Invitation.trip_id == "trip_kazan",
                Invitation.status == "active",
            )
        ).all()
    )


def test_owner_issues_single_active_link(client, db, seeded):
    first = client.post(INV_URL)

    assert first.status_code == 201, first.text
    body = first.json()
    assert len(body["token"]) >= 22
    assert "expires_at" in body

    second = client.post(INV_URL)
    assert second.status_code == 201
    assert second.json()["token"] != body["token"]

    assert len(active_invitations(db)) == 1


def test_member_cannot_issue(client, seeded, current_user):
    current_user["id"] = "boris"

    response = client.post(INV_URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_outsider_gets_404_without_data(client, seeded, current_user):
    current_user["id"] = "gleb"

    response = client.post(INV_URL)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_owner_revokes_active_link(client, db, seeded):
    client.post(INV_URL)

    response = client.delete(CURRENT_URL)

    assert response.status_code == 204
    assert response.content == b""
    assert active_invitations(db) == []


def test_revoke_without_active_link_conflicts(client, seeded):
    response = client.delete(CURRENT_URL)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_issue_without_token_401(anon_client, seeded):
    response = anon_client.post(INV_URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
