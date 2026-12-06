from datetime import date

from sqlalchemy import func, select

from app.infra.models import Day, Trip, TripMember


def payload(**overrides):
    data = {
        "title": "Казань",
        "destination": "Казань",
        "start_date": "2027-03-12",
        "end_date": "2027-03-15",
        "currency": "RUB",
    }
    data.update(overrides)
    return data


def first_field(body):
    return body["error"]["fields"][0]


def test_create_trip_returns_owner_and_days(client, db):
    response = client.post("/api/v1/trips", json=payload())

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Казань"
    assert body["destination"] == "Казань"
    assert body["start_date"] == "2027-03-12"
    assert body["end_date"] == "2027-03-15"
    assert body["currency"] == "RUB"
    assert body["members_count"] == 1
    assert body["days_count"] == 4

    trip = db.get(Trip, body["id"])
    assert trip is not None
    assert trip.title == "Казань"
    assert trip.owner_id == "anya"

    owner = db.get(TripMember, body["owner_member_id"])
    assert owner is not None
    assert owner.trip_id == body["id"]
    assert owner.user_id == "anya"
    assert owner.role == "owner"

    days = db.scalars(
        select(Day).where(Day.trip_id == body["id"]).order_by(Day.date)
    ).all()
    assert [day.date for day in days] == [
        date(2027, 3, 12),
        date(2027, 3, 13),
        date(2027, 3, 14),
        date(2027, 3, 15),
    ]


def test_owner_member_is_the_only_owner(client, db):
    response = client.post("/api/v1/trips", json=payload())
    body = response.json()

    owners = db.scalars(
        select(TripMember).where(
            TripMember.trip_id == body["id"], TripMember.role == "owner"
        )
    ).all()
    assert len(owners) == 1
    assert owners[0].id == body["owner_member_id"]
    assert owners[0].user_id == "anya"


def test_single_day_trip_creates_one_day(client, db):
    response = client.post(
        "/api/v1/trips",
        json=payload(start_date="2027-03-12", end_date="2027-03-12"),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["days_count"] == 1
    days = db.scalars(select(Day).where(Day.trip_id == body["id"])).all()
    assert [day.date for day in days] == [date(2027, 3, 12)]


def test_end_before_start_is_rejected(client, db):
    response = client.post(
        "/api/v1/trips",
        json=payload(start_date="2027-03-12", end_date="2027-03-11"),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"
    field = first_field(response.json())
    assert field["field"] == "end_date"
    assert field["message"] == "Дата окончания должна быть позже начала"
    assert db.scalar(select(func.count()).select_from(Trip)) == 0
    assert db.scalar(select(func.count()).select_from(TripMember)) == 0
    assert db.scalar(select(func.count()).select_from(Day)) == 0


def test_blank_title_is_rejected(client, db):
    response = client.post("/api/v1/trips", json=payload(title="   "))

    assert response.status_code == 400
    assert first_field(response.json())["field"] == "title"
    assert db.scalar(select(func.count()).select_from(Trip)) == 0


def test_blank_destination_is_rejected(client, db):
    response = client.post("/api/v1/trips", json=payload(destination=""))

    assert response.status_code == 400
    assert first_field(response.json())["field"] == "destination"
    assert db.scalar(select(func.count()).select_from(Trip)) == 0


def test_bad_currency_is_rejected(client, db):
    response = client.post("/api/v1/trips", json=payload(currency="руб"))

    assert response.status_code == 400
    assert first_field(response.json())["field"] == "currency"
    assert db.scalar(select(func.count()).select_from(Trip)) == 0


def test_create_without_token_is_unauthorized(anon_client):
    response = anon_client.post("/api/v1/trips", json=payload())

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_create_writes_trip_member_and_days_together(client, db):
    before_trips = db.scalar(select(func.count()).select_from(Trip))
    before_members = db.scalar(select(func.count()).select_from(TripMember))
    before_days = db.scalar(select(func.count()).select_from(Day))

    response = client.post("/api/v1/trips", json=payload())
    assert response.status_code == 201
    body = response.json()

    assert db.scalar(select(func.count()).select_from(Trip)) == before_trips + 1
    assert db.scalar(select(func.count()).select_from(TripMember)) == before_members + 1
    assert db.scalar(select(func.count()).select_from(Day)) == before_days + body["days_count"]
