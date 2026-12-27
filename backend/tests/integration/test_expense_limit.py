"""Приёмочные проверки изменения ДЗ 12: лимит 500 расходов (НФТ-12).

Проверки подготовлены по требованиям, без чтения реализации: контракт — `api.md` §2.2,
норма — `spec-blocks.md` §4 (НФТ-12), случаи — `testing.md` §17.
"""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infra.models import Expense, ExpenseShare

EXPENSES_URL = "/api/v1/trips/trip_kazan/expenses"
MAX_EXPENSES = 500


def payload(**overrides):
    data = {
        "amount_minor": 100,
        "payer_member_id": "anya",
        "category_code": "food",
        "day": "2027-03-12",
        "split_member_ids": ["anya", "boris"],
    }
    data.update(overrides)
    return data


def seed_expenses(db: Session, count: int) -> None:
    """Создаёт `count` строк `EXPENSE` поездки напрямую в БД (предусловие проверки)."""
    db.add_all(
        [
            Expense(
                id=f"bulk_{index}",
                trip_id="trip_kazan",
                amount_minor=100,
                payer_id="anya",
                category_code="food",
                day_id="day_12",
                author_id="anya",
            )
            for index in range(count)
        ]
    )
    db.commit()


def expenses_count(db: Session) -> int:
    db.expire_all()
    return db.scalar(select(func.count()).select_from(Expense)) or 0


def shares_count(db: Session) -> int:
    db.expire_all()
    return db.scalar(select(func.count()).select_from(ExpenseShare)) or 0


def test_tc_exp_limit_01_below_limit_allows_creation(
    client: TestClient, db: Session, seeded: None
) -> None:
    seed_expenses(db, MAX_EXPENSES - 1)

    response = client.post(EXPENSES_URL, json=payload())

    assert response.status_code == 201, response.text
    assert expenses_count(db) == MAX_EXPENSES


def test_tc_exp_limit_02_at_limit_rejects_new_expense(
    client: TestClient, db: Session, seeded: None
) -> None:
    seed_expenses(db, MAX_EXPENSES)

    response = client.post(EXPENSES_URL, json=payload())

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "limit_exceeded"
    assert response.json()["error"]["message"] == "Лимит расходов"
    assert expenses_count(db) == MAX_EXPENSES


def test_tc_exp_limit_03_no_shares_written_at_limit(
    client: TestClient, db: Session, seeded: None
) -> None:
    seed_expenses(db, MAX_EXPENSES)

    client.post(EXPENSES_URL, json=payload())

    assert shares_count(db) == 0


def test_tc_exp_limit_04_outsider_gets_404_at_limit(
    client: TestClient, db: Session, seeded: None, current_user
) -> None:
    seed_expenses(db, MAX_EXPENSES)
    current_user["id"] = "gleb"

    response = client.post(EXPENSES_URL, json=payload())

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Не найдено"}}
    assert expenses_count(db) == MAX_EXPENSES
