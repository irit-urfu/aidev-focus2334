from app.infra.models import TripMember

LEAVE_URL = "/api/v1/trips/trip_kazan/members/me"


def test_owner_cannot_leave(client, db, seeded):
    response = client.delete(LEAVE_URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"
    assert db.get(TripMember, "anya") is not None


def test_member_without_expenses_leaves(client, db, seeded, current_user):
    current_user["id"] = "vera"

    response = client.delete(LEAVE_URL)

    assert response.status_code == 204
    assert response.content == b""
    assert db.get(TripMember, "vera") is None


def test_member_in_expenses_cannot_leave(client, db, seeded_expenses, current_user):
    current_user["id"] = "boris"

    response = client.delete(LEAVE_URL)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"
    assert db.get(TripMember, "boris") is not None


def test_outsider_gets_404_without_data(client, seeded, current_user):
    current_user["id"] = "gleb"

    response = client.delete(LEAVE_URL)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_unknown_trip_404(client, seeded):
    response = client.delete("/api/v1/trips/unknown/members/me")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_leave_without_token_401(anon_client, seeded):
    response = anon_client.delete(LEAVE_URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
