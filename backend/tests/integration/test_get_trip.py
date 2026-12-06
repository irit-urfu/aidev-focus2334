from app.infra.models import Trip, TripMember


def test_participant_reads_trip_with_members_and_days(client, seeded):
    response = client.get("/api/v1/trips/trip_kazan")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "trip_kazan"
    assert body["title"] == "Казань"
    assert body["destination"] == "Казань"
    assert body["start_date"] == "2027-03-12"
    assert body["end_date"] == "2027-03-15"
    assert body["currency"] == "RUB"
    assert body["owner_member_id"] == "anya"
    assert body["members_count"] == 3
    assert body["days_count"] == 4
    assert body["days"] == [
        "2027-03-12",
        "2027-03-13",
        "2027-03-14",
        "2027-03-15",
    ]


def test_members_are_ordered_and_have_roles(client, seeded):
    body = client.get("/api/v1/trips/trip_kazan").json()

    members = body["members"]
    assert [member["member_id"] for member in members] == ["anya", "boris", "vera"]
    assert [member["role"] for member in members] == ["owner", "member", "member"]
    assert [member["name"] for member in members] == ["Аня", "Борис", "Вера"]
    assert [member["member_id"] for member in members if member["role"] == "owner"] == [
        "anya"
    ]


def test_outsider_gets_404_without_data(client, current_user, seeded):
    current_user["id"] = "gleb"

    response = client.get("/api/v1/trips/trip_kazan")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert "title" not in body
    assert "destination" not in body
    assert "owner_member_id" not in body
    assert "members" not in body


def test_unknown_trip_gets_404(client, seeded):
    response = client.get("/api/v1/trips/unknown")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_get_without_token_is_unauthorized(anon_client, seeded):
    response = anon_client.get("/api/v1/trips/trip_kazan")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_created_trip_can_be_read_back(client, current_user, db):
    created = client.post(
        "/api/v1/trips",
        json={
            "title": "Сочи",
            "destination": "Сочи",
            "start_date": "2027-05-01",
            "end_date": "2027-05-03",
            "currency": "RUB",
        },
    )
    assert created.status_code == 201
    created_body = created.json()

    response = client.get(f"/api/v1/trips/{created_body['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created_body["id"]
    assert body["days_count"] == created_body["days_count"] == 3
    assert body["owner_member_id"] == created_body["owner_member_id"]
    assert body["days"] == ["2027-05-01", "2027-05-02", "2027-05-03"]

    assert db.get(Trip, body["id"]) is not None
    assert db.get(TripMember, body["owner_member_id"]).role == "owner"


def test_non_member_of_created_trip_gets_404(client, current_user, db):
    created = client.post(
        "/api/v1/trips",
        json={
            "title": "Сочи",
            "destination": "Сочи",
            "start_date": "2027-05-01",
            "end_date": "2027-05-03",
            "currency": "RUB",
        },
    ).json()

    current_user["id"] = "boris"
    response = client.get(f"/api/v1/trips/{created['id']}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
