from datetime import datetime, timezone

import app.domain.activities as activities_domain
from app.infra.models import Activity

DAY_URL = "/api/v1/trips/trip_kazan/days/2027-03-12"
ACTIVITIES_URL = f"{DAY_URL}/activities"


def activity_payload(**overrides):
    data = {
        "title": "Казанский кремль",
        "time": "10:00",
        "place": "ул. Кремлёвская",
        "planned_cost_minor": 70000,
        "category_code": "excursions",
    }
    data.update(overrides)
    return data


def create_activity(client, **overrides):
    response = client.post(ACTIVITIES_URL, json=activity_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def patch_url(activity_id: str) -> str:
    return f"/api/v1/activities/{activity_id}"


def test_author_edits_own_activity(client, db, seeded):
    created = create_activity(client)

    response = client.patch(
        patch_url(created["id"]),
        json=activity_payload(title="Кремль", planned_cost_minor=90000),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["title"] == "Кремль"
    assert body["planned_cost_minor"] == 90000
    assert body["id"] == created["id"]


def test_member_cannot_edit_foreign_activity(client, seeded, current_user):
    created = create_activity(client)
    current_user["id"] = "boris"

    response = client.patch(
        patch_url(created["id"]), json=activity_payload(title="Чужое")
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_owner_can_edit_any_activity(client, seeded, current_user):
    current_user["id"] = "boris"
    created = create_activity(client)
    current_user["id"] = "anya"

    response = client.patch(
        patch_url(created["id"]), json=activity_payload(title="Правка владельца")
    )

    assert response.status_code == 200, response.text
    assert response.json()["title"] == "Правка владельца"


def test_outsider_gets_404_without_data(client, seeded, current_user):
    created = create_activity(client)
    current_user["id"] = "gleb"

    response = client.patch(patch_url(created["id"]), json=activity_payload())

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_unknown_activity_404(client, seeded):
    response = client.patch("/api/v1/activities/unknown", json=activity_payload())

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_blank_title_rejected(client, seeded):
    created = create_activity(client)

    response = client.patch(patch_url(created["id"]), json=activity_payload(title=""))

    assert response.status_code == 400
    assert response.json()["error"]["fields"][0]["field"] == "title"


def test_last_write_wins_bumps_version(client, db, seeded, monkeypatch):
    created = create_activity(client)
    fixed = datetime(2027, 3, 20, 10, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(activities_domain, "utcnow", lambda: fixed)

    first = client.patch(patch_url(created["id"]), json=activity_payload(title="Первое"))
    second = client.patch(patch_url(created["id"]), json=activity_payload(title="Второе"))

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    db.expire_all()
    row = db.get(Activity, created["id"])
    assert row is not None
    assert row.title == "Второе"
    assert row.version == 3


def test_patch_without_token_401(anon_client, seeded):
    response = anon_client.patch(
        "/api/v1/activities/unknown", json=activity_payload()
    )

    assert response.status_code == 401
