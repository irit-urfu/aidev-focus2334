from datetime import datetime, timezone

import app.domain.trips as trips_domain
from app.infra.models import Trip

EDIT_URL = "/api/v1/trips/trip_kazan"


def payload(**overrides):
    data = {"title": "Казань, весна"}
    data.update(overrides)
    return data


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def test_owner_edits_title(client, db, seeded):
    response = client.patch(EDIT_URL, json=payload())

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == "trip_kazan"
    assert body["title"] == "Казань, весна"
    assert body["owner_member_id"] == "anya"
    assert body["members_count"] == 3
    assert body["days_count"] == 4

    db.expire_all()
    assert db.get(Trip, "trip_kazan").title == "Казань, весна"


def test_member_cannot_edit(client, db, seeded, current_user):
    current_user["id"] = "boris"

    response = client.patch(EDIT_URL, json=payload(title="Другое"))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"
    db.expire_all()
    assert db.get(Trip, "trip_kazan").title == "Казань"


def test_outsider_gets_404_without_data(client, db, seeded, current_user):
    current_user["id"] = "gleb"

    response = client.patch(EDIT_URL, json=payload(title="Другое"))

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert "title" not in body
    db.expire_all()
    assert db.get(Trip, "trip_kazan").title == "Казань"


def test_unknown_trip_404(client, seeded):
    response = client.patch("/api/v1/trips/unknown", json=payload())

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_blank_title_rejected(client, db, seeded):
    response = client.patch(EDIT_URL, json=payload(title="   "))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"
    field = response.json()["error"]["fields"][0]
    assert field["field"] == "title"
    assert field["message"] == "Укажите название"
    db.expire_all()
    assert db.get(Trip, "trip_kazan").title == "Казань"


def test_last_write_wins_bumps_version(client, db, seeded, monkeypatch):
    fixed = datetime(2027, 3, 20, 10, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(trips_domain, "utcnow", lambda: fixed)

    first = client.patch(EDIT_URL, json=payload(title="Первое"))
    second = client.patch(EDIT_URL, json=payload(title="Второе"))

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    db.expire_all()
    trip = db.get(Trip, "trip_kazan")
    assert trip.title == "Второе"
    assert trip.version == 3
    assert as_utc(trip.updated_at) == fixed


def test_patch_without_token_401(anon_client, seeded):
    response = anon_client.patch(EDIT_URL, json=payload())

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
