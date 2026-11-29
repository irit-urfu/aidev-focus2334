from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import app.domain.expenses as expenses_domain
from app.infra.models import Expense, ExpenseShare
from app.main import app

CREATE_URL = "/api/v1/trips/trip_kazan/expenses"
BALANCES_URL = "/api/v1/trips/trip_kazan/balances"


def patch_url(expense_id: str) -> str:
    return f"/api/v1/expenses/{expense_id}"


def delete_url(expense_id: str) -> str:
    return f"/api/v1/expenses/{expense_id}"


def payload(**overrides):
    data = {
        "amount_minor": 90000,
        "payer_member_id": "anya",
        "category_code": "food",
        "day": "2027-03-12",
        "split_member_ids": ["anya", "boris"],
    }
    data.update(overrides)
    return data


def shares_map(body: dict) -> dict[str, int]:
    return {share["member_id"]: share["share_minor"] for share in body["shares"]}


def error_fields(response) -> dict[str, str]:
    return {field["field"]: field["message"] for field in response.json()["error"]["fields"]}


def create_expense(client: TestClient, **overrides) -> dict:
    response = client.post(CREATE_URL, json=payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def rows_count(db: Session, model) -> int:
    db.expire_all()
    return db.scalar(select(func.count()).select_from(model)) or 0


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def balances_map(client: TestClient) -> dict[str, int]:
    response = client.get(BALANCES_URL)
    assert response.status_code == 200, response.text
    return {
        item["member_id"]: item["balance_minor"]
        for item in response.json()["balances"]
    }


def test_tc_edit_01_recalculates_shares_and_balances(
    client: TestClient, db: Session, seeded: None
) -> None:
    created = create_expense(
        client, amount_minor=90000, split_member_ids=["anya", "boris", "vera"]
    )
    assert shares_map(created) == {"anya": 30000, "boris": 30000, "vera": 30000}

    response = client.patch(
        patch_url(created["id"]),
        json=payload(amount_minor=90000, split_member_ids=["anya", "boris"]),
    )

    assert response.status_code == 200, response.text
    assert shares_map(response.json()) == {"anya": 45000, "boris": 45000}
    assert sum(shares_map(response.json()).values()) == 90000
    assert rows_count(db, ExpenseShare) == 2
    assert "vera" not in shares_map(response.json())
    assert balances_map(client) == {"anya": 45000, "boris": -45000, "vera": 0}


def test_tc_edit_02_remainder_is_recalculated(
    client: TestClient, seeded: None
) -> None:
    created = create_expense(
        client, amount_minor=300001, split_member_ids=["anya", "boris"]
    )

    response = client.patch(
        patch_url(created["id"]),
        json=payload(amount_minor=300001, split_member_ids=["anya", "boris"]),
    )

    assert response.status_code == 200, response.text
    assert shares_map(response.json()) == {"anya": 150001, "boris": 150000}
    assert sum(shares_map(response.json()).values()) == 300001


def test_tc_edit_03_author_edits_own_expense(
    client: TestClient, seeded: None, current_user
) -> None:
    current_user["id"] = "boris"
    created = create_expense(client, payer_member_id="boris")

    response = client.patch(
        patch_url(created["id"]),
        json=payload(amount_minor=60000, payer_member_id="boris"),
    )

    assert response.status_code == 200, response.text
    assert response.json()["amount_minor"] == 60000


def test_tc_edit_04_member_cannot_edit_foreign_expense(
    client: TestClient, db: Session, seeded: None, current_user
) -> None:
    created = create_expense(client)
    current_user["id"] = "boris"

    response = client.patch(
        patch_url(created["id"]), json=payload(amount_minor=1000)
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"
    db.expire_all()
    row = db.get(Expense, created["id"])
    assert row is not None and row.amount_minor == 90000
    assert rows_count(db, ExpenseShare) == 2


def test_tc_edit_05_owner_can_edit_any_expense(
    client: TestClient, seeded: None, current_user
) -> None:
    current_user["id"] = "boris"
    created = create_expense(client, payer_member_id="boris")
    current_user["id"] = "anya"

    response = client.patch(
        patch_url(created["id"]),
        json=payload(amount_minor=120000, payer_member_id="boris"),
    )

    assert response.status_code == 200, response.text
    assert response.json()["amount_minor"] == 120000


def test_tc_edit_06_outsider_gets_404_without_data(
    client: TestClient, db: Session, seeded: None, current_user
) -> None:
    created = create_expense(client)
    current_user["id"] = "gleb"

    response = client.patch(
        patch_url(created["id"]), json=payload(amount_minor=1000)
    )

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "not_found", "message": "Не найдено"}
    }
    db.expire_all()
    row = db.get(Expense, created["id"])
    assert row is not None and row.amount_minor == 90000


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"amount_minor": 0}, "amount_minor"),
        ({"split_member_ids": []}, "split_member_ids"),
        ({"split_member_ids": ["anya", "anya"]}, "split_member_ids"),
        ({"day": "2027-03-16"}, "day"),
        ({"payer_member_id": "gleb"}, "payer_member_id"),
        ({"category_code": "unknown"}, "category_code"),
    ],
)
def test_tc_edit_07_invalid_patch_is_rejected(
    client: TestClient,
    db: Session,
    seeded: None,
    overrides: dict,
    field: str,
) -> None:
    created = create_expense(client)

    response = client.patch(patch_url(created["id"]), json=payload(**overrides))

    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "validation_failed"
    assert field in error_fields(response)
    db.expire_all()
    row = db.get(Expense, created["id"])
    assert row is not None and row.amount_minor == 90000
    assert rows_count(db, ExpenseShare) == 2


def test_tc_edit_08_author_deletes_expense_and_shares(
    client: TestClient, db: Session, seeded: None
) -> None:
    created = create_expense(client)

    response = client.delete(delete_url(created["id"]))

    assert response.status_code == 204
    assert response.content == b""
    assert rows_count(db, Expense) == 0
    assert rows_count(db, ExpenseShare) == 0
    assert balances_map(client) == {"anya": 0, "boris": 0, "vera": 0}
    assert client.delete(delete_url(created["id"])).status_code == 404


def test_tc_edit_09_delete_permissions(
    client: TestClient, db: Session, seeded: None, current_user
) -> None:
    created = create_expense(client)
    current_user["id"] = "boris"
    assert client.delete(delete_url(created["id"])).status_code == 403
    assert rows_count(db, Expense) == 1

    current_user["id"] = "anya"
    assert client.delete(delete_url(created["id"])).status_code == 204

    current_user["id"] = "boris"
    foreign = create_expense(client, payer_member_id="boris")
    current_user["id"] = "anya"
    assert client.delete(delete_url(foreign["id"])).status_code == 204


def test_tc_edit_10_outsider_cannot_delete(
    client: TestClient, db: Session, seeded: None, current_user
) -> None:
    created = create_expense(client)
    current_user["id"] = "gleb"

    response = client.delete(delete_url(created["id"]))

    assert response.status_code == 404
    assert rows_count(db, Expense) == 1


def test_tc_edit_11_missing_token_returns_401() -> None:
    with TestClient(app) as bare_client:
        patch_response = bare_client.patch(
            patch_url("missing"), json=payload(amount_minor=1000)
        )
        delete_response = bare_client.delete(delete_url("missing"))

    for response in (patch_response, delete_response):
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"


def test_tc_edit_12_equal_timestamps_use_higher_version(
    client: TestClient, db: Session, seeded: None, monkeypatch
) -> None:
    created = create_expense(client)
    fixed = datetime(2027, 3, 20, 10, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(expenses_domain, "utcnow", lambda: fixed)

    first = client.patch(
        patch_url(created["id"]), json=payload(amount_minor=100000)
    )
    second = client.patch(
        patch_url(created["id"]), json=payload(amount_minor=200000)
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    db.expire_all()
    row = db.get(Expense, created["id"])
    assert row is not None
    assert row.amount_minor == 200000
    assert row.version == 3
    assert as_utc(row.updated_at) == fixed


def test_tc_edit_13_later_timestamp_wins(
    client: TestClient, db: Session, seeded: None, monkeypatch
) -> None:
    created = create_expense(client)
    first_time = datetime(2027, 3, 20, 10, 0, 0, tzinfo=timezone.utc)
    second_time = datetime(2027, 3, 20, 10, 1, 0, tzinfo=timezone.utc)

    monkeypatch.setattr(expenses_domain, "utcnow", lambda: first_time)
    assert (
        client.patch(
            patch_url(created["id"]), json=payload(amount_minor=100000)
        ).status_code
        == 200
    )
    monkeypatch.setattr(expenses_domain, "utcnow", lambda: second_time)
    assert (
        client.patch(
            patch_url(created["id"]), json=payload(amount_minor=200000)
        ).status_code
        == 200
    )

    db.expire_all()
    row = db.get(Expense, created["id"])
    assert row is not None
    assert row.amount_minor == 200000
    assert row.version == 3
    assert as_utc(row.updated_at) == second_time


def test_tc_edit_14_patch_keeps_created_at_and_bumps_version(
    client: TestClient, db: Session, seeded: None, monkeypatch
) -> None:
    created = create_expense(client)
    db.expire_all()
    before = db.get(Expense, created["id"])
    assert before is not None
    created_at = as_utc(before.created_at)
    before_version = before.version
    fixed = datetime(2027, 3, 20, 10, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(expenses_domain, "utcnow", lambda: fixed)

    response = client.patch(
        patch_url(created["id"]), json=payload(amount_minor=100000)
    )

    assert response.status_code == 200, response.text
    db.expire_all()
    after = db.get(Expense, created["id"])
    assert after is not None
    assert as_utc(after.created_at) == created_at
    assert as_utc(after.updated_at) == fixed
    assert after.version == before_version + 1


def test_tc_edit_16_patch_response_shape(
    client: TestClient, seeded: None
) -> None:
    created = create_expense(client)

    response = client.patch(
        patch_url(created["id"]),
        json=payload(amount_minor=100000, split_member_ids=["anya", "boris"]),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {
        "id",
        "amount_minor",
        "payer_member_id",
        "category_code",
        "day",
        "shares",
        "warnings",
    }
    assert body["id"] == created["id"]
    assert body["amount_minor"] == 100000
    assert body["warnings"] == []


def test_tc_edit_17_delete_removes_shares_explicitly(
    client: TestClient, db: Session, seeded: None
) -> None:
    created = create_expense(client)
    assert rows_count(db, ExpenseShare) == 2

    assert client.delete(delete_url(created["id"])).status_code == 204

    assert rows_count(db, ExpenseShare) == 0
    assert rows_count(db, Expense) == 0
