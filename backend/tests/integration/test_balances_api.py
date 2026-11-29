from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infra.models import Expense, ExpenseShare
from app.main import app

BALANCES_URL = "/api/v1/trips/trip_kazan/balances"
SETTLEMENT_URL = "/api/v1/trips/trip_kazan/settlement"
NOTE = "Только предложение — платите сами, сервис не проводит платежи"


def rows_count(db: Session, model) -> int:
    db.expire_all()
    return db.scalar(select(func.count()).select_from(model)) or 0


def test_tc_bal_03_balances_match_design_data(
    client: TestClient, seeded: None, seeded_expenses: None
) -> None:
    response = client.get(BALANCES_URL)

    assert response.status_code == 200, response.text
    body = response.json()
    balances = {item["member_id"]: item for item in body["balances"]}
    assert balances["anya"] == {
        "member_id": "anya",
        "name": "Аня",
        "paid_minor": 300000,
        "shares_minor": 210000,
        "balance_minor": 90000,
    }
    assert balances["boris"] == {
        "member_id": "boris",
        "name": "Борис",
        "paid_minor": 120000,
        "shares_minor": 210000,
        "balance_minor": -90000,
    }
    assert balances["vera"]["balance_minor"] == 0
    assert sum(item["balance_minor"] for item in body["balances"]) == 0


def test_tc_bal_08_settlement_matches_design_data(
    client: TestClient, seeded: None, seeded_expenses: None
) -> None:
    response = client.get(SETTLEMENT_URL)

    assert response.status_code == 200, response.text
    assert response.json() == {
        "transfers": [
            {
                "from_member_id": "boris",
                "to_member_id": "anya",
                "amount_minor": 90000,
            }
        ],
        "note": NOTE,
    }


def test_tc_bal_09_empty_trip_has_zero_balances_and_no_transfers(
    client: TestClient, seeded: None
) -> None:
    balances_response = client.get(BALANCES_URL)
    settlement_response = client.get(SETTLEMENT_URL)

    assert balances_response.status_code == 200, balances_response.text
    balances = balances_response.json()["balances"]
    assert [item["member_id"] for item in balances] == ["anya", "boris", "vera"]
    assert all(item["paid_minor"] == 0 for item in balances)
    assert all(item["shares_minor"] == 0 for item in balances)
    assert all(item["balance_minor"] == 0 for item in balances)
    assert settlement_response.status_code == 200, settlement_response.text
    assert settlement_response.json() == {"transfers": [], "note": NOTE}


def test_tc_bal_10_outsider_gets_404_without_data(
    client: TestClient, seeded: None, seeded_expenses: None, current_user
) -> None:
    current_user["id"] = "gleb"

    for url in (BALANCES_URL, SETTLEMENT_URL):
        response = client.get(url)

        assert response.status_code == 404
        assert response.json() == {
            "error": {"code": "not_found", "message": "Не найдено"}
        }
        assert "Казань" not in response.text
        assert "anya" not in response.text


def test_tc_bal_11_missing_token_returns_401() -> None:
    with TestClient(app) as bare_client:
        balances_response = bare_client.get(BALANCES_URL)
        settlement_response = bare_client.get(SETTLEMENT_URL)

    for response in (balances_response, settlement_response):
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"


def test_tc_bal_12_endpoints_do_not_write(
    client: TestClient, db: Session, seeded: None, seeded_expenses: None
) -> None:
    expenses_before = rows_count(db, Expense)
    shares_before = rows_count(db, ExpenseShare)

    assert client.get(BALANCES_URL).status_code == 200
    assert client.get(SETTLEMENT_URL).status_code == 200

    assert rows_count(db, Expense) == expenses_before
    assert rows_count(db, ExpenseShare) == shares_before
