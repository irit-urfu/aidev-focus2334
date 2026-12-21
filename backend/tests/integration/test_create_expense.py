from datetime import date, datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infra.models import Day, Expense, ExpenseShare, Trip, TripMember
from app.main import app

EXPENSES_URL = "/api/v1/trips/trip_kazan/expenses"


def payload(**overrides):
    data = {
        "amount_minor": 300000,
        "payer_member_id": "anya",
        "category_code": "food",
        "day": "2027-03-12",
        "split_member_ids": ["anya", "boris"],
    }
    data.update(overrides)
    return data


def error_fields(response) -> dict[str, str]:
    return {field["field"]: field["message"] for field in response.json()["error"]["fields"]}


def expenses_count(db: Session) -> int:
    db.expire_all()
    return db.scalar(select(func.count()).select_from(Expense)) or 0


def shares_count(db: Session) -> int:
    db.expire_all()
    return db.scalar(select(func.count()).select_from(ExpenseShare)) or 0


def seed_expenses(
    db: Session,
    count: int,
    trip_id: str = "trip_kazan",
    member_id: str = "anya",
    day_id: str = "day_12",
) -> list[str]:
    expense_ids = [f"limit_exp_{index:04}" for index in range(count)]
    db.add_all(
        [
            Expense(
                id=expense_id,
                trip_id=trip_id,
                amount_minor=100,
                payer_id=member_id,
                category_code="food",
                day_id=day_id,
                author_id="anya",
            )
            for expense_id in expense_ids
        ]
    )
    db.add_all(
        [
            ExpenseShare(expense_id=expense_id, member_id=member_id, share_minor=100)
            for expense_id in expense_ids
        ]
    )
    db.commit()
    return expense_ids


def trip_expenses_count(db: Session, trip_id: str) -> int:
    db.expire_all()
    return (
        db.scalar(
            select(func.count()).select_from(Expense).where(Expense.trip_id == trip_id)
        )
        or 0
    )


def test_tc_exp_01_create_expense_with_equal_split(
    client: TestClient, db: Session, seeded: None
) -> None:
    response = client.post(EXPENSES_URL, json=payload())

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["amount_minor"] == 300000
    assert body["payer_member_id"] == "anya"
    assert body["category_code"] == "food"
    assert body["day"] == "2027-03-12"
    assert {share["member_id"]: share["share_minor"] for share in body["shares"]} == {
        "anya": 150000,
        "boris": 150000,
    }
    assert sum(share["share_minor"] for share in body["shares"]) == 300000
    assert body["warnings"] == []
    assert expenses_count(db) == 1
    assert shares_count(db) == 2


def test_tc_exp_06_zero_amount_is_rejected(
    client: TestClient, db: Session, seeded: None
) -> None:
    response = client.post(EXPENSES_URL, json=payload(amount_minor=0))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"
    assert error_fields(response)["amount_minor"] == "Сумма должна быть больше 0"
    assert expenses_count(db) == 0


def test_tc_exp_07_empty_split_is_rejected(
    client: TestClient, db: Session, seeded: None
) -> None:
    response = client.post(EXPENSES_URL, json=payload(split_member_ids=[]))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"
    assert (
        error_fields(response)["split_member_ids"]
        == "Выберите хотя бы одного участника деления"
    )
    assert expenses_count(db) == 0


def test_tc_exp_08_day_outside_trip_is_rejected(
    client: TestClient, db: Session, seeded: None
) -> None:
    response = client.post(EXPENSES_URL, json=payload(day="2027-03-16"))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"
    assert error_fields(response)["day"] == "День расхода вне диапазона поездки"
    assert expenses_count(db) == 0


def test_tc_exp_09_payer_not_trip_member_is_rejected(
    client: TestClient, db: Session, seeded: None
) -> None:
    response = client.post(EXPENSES_URL, json=payload(payer_member_id="gleb"))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"
    assert (
        error_fields(response)["payer_member_id"]
        == "Плательщик должен быть участником поездки"
    )
    assert expenses_count(db) == 0


def test_tc_exp_10_split_member_not_in_trip_is_rejected(
    client: TestClient, db: Session, seeded: None
) -> None:
    response = client.post(
        EXPENSES_URL, json=payload(split_member_ids=["anya", "gleb"])
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"
    assert (
        error_fields(response)["split_member_ids"]
        == "Участник деления не входит в поездку"
    )
    assert expenses_count(db) == 0


def test_tc_exp_11_outsider_gets_404_without_data(
    client: TestClient, db: Session, seeded: None, current_user
) -> None:
    current_user["id"] = "gleb"

    response = client.post(EXPENSES_URL, json=payload())

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Не найдено"}}
    assert expenses_count(db) == 0


def test_tc_exp_13_unknown_category_is_rejected(
    client: TestClient, db: Session, seeded: None
) -> None:
    response = client.post(EXPENSES_URL, json=payload(category_code="unknown"))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"
    assert error_fields(response)["category_code"] == "Категория не найдена"
    assert expenses_count(db) == 0


def test_tc_exp_14_duplicate_split_member_is_rejected(
    client: TestClient, db: Session, seeded: None
) -> None:
    response = client.post(
        EXPENSES_URL, json=payload(split_member_ids=["anya", "anya"])
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"
    assert (
        error_fields(response)["split_member_ids"]
        == "Участник деления указан дважды"
    )
    assert expenses_count(db) == 0


def test_tc_exp_15_missing_token_returns_401() -> None:
    with TestClient(app) as bare_client:
        response = bare_client.post(EXPENSES_URL, json=payload())

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_response_day_is_iso_date(client: TestClient, seeded: None) -> None:
    response = client.post(EXPENSES_URL, json=payload(day="2027-03-13"))

    assert response.status_code == 201, response.text
    assert response.json()["day"] == date(2027, 3, 13).isoformat()


def test_expense_limit_allows_the_500th_expense(
    client: TestClient, db: Session, seeded: None
) -> None:
    seed_expenses(db, 499)

    response = client.post(EXPENSES_URL, json=payload())

    assert response.status_code == 201, response.text
    assert expenses_count(db) == 500
    assert shares_count(db) == 501


def test_expense_limit_rejects_501st_without_persisting_rows(
    client: TestClient, db: Session, seeded: None
) -> None:
    seed_expenses(db, 500)
    shares_before = shares_count(db)

    response = client.post(EXPENSES_URL, json=payload())

    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "limit_exceeded",
            "message": "В поездке не может быть больше 500 расходов",
        }
    }
    assert expenses_count(db) == 500
    assert shares_count(db) == shares_before


def test_expense_limit_is_per_trip(
    client: TestClient, db: Session, seeded: None
) -> None:
    seed_expenses(db, 500)
    db.add(
        Trip(
            id="trip_rome",
            title="Рим",
            destination="Рим",
            start_date=date(2027, 3, 12),
            end_date=date(2027, 3, 15),
            currency="RUB",
            owner_id="anya",
        )
    )
    db.add(
        TripMember(
            id="anya_rome",
            trip_id="trip_rome",
            user_id="anya",
            role="owner",
            joined_at=datetime(2027, 3, 1, 10, 0, tzinfo=timezone.utc),
        )
    )
    db.add(Day(id="day_rome", trip_id="trip_rome", date=date(2027, 3, 12)))
    db.commit()

    response = client.post(
        "/api/v1/trips/trip_rome/expenses",
        json=payload(payer_member_id="anya_rome", split_member_ids=["anya_rome"]),
    )

    assert response.status_code == 201, response.text
    assert trip_expenses_count(db, "trip_kazan") == 500
    assert trip_expenses_count(db, "trip_rome") == 1


def test_expense_limit_slot_is_released_after_delete(
    client: TestClient, db: Session, seeded: None
) -> None:
    seed_expenses(db, 500)

    deleted = client.delete("/api/v1/expenses/limit_exp_0000")
    created = client.post(EXPENSES_URL, json=payload())

    assert deleted.status_code == 204
    assert created.status_code == 201, created.text
    assert expenses_count(db) == 500


def test_editing_expense_at_limit_does_not_add_an_expense(
    client: TestClient, db: Session, seeded: None
) -> None:
    seed_expenses(db, 500)

    response = client.patch(
        "/api/v1/expenses/limit_exp_0000", json=payload(amount_minor=200)
    )

    assert response.status_code == 200, response.text
    assert response.json()["amount_minor"] == 200
    assert expenses_count(db) == 500
