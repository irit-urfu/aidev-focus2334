from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infra.models import Expense, ExpenseShare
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
