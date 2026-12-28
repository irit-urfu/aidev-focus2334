from datetime import date, datetime, timezone

from app.infra.models import Expense, ExpenseShare, Trip, TripMember

BALANCES_URL = "/api/v1/trips/t1/balances"


def test_member_without_user_row_is_shown_in_balances(client, db):
    db.add(
        Trip(
            id="t1",
            title="Поездка",
            destination="Казань",
            start_date=date(2027, 3, 12),
            end_date=date(2027, 3, 12),
            currency="RUB",
            owner_id="anya",
        )
    )
    db.add_all(
        [
            TripMember(
                id="m1",
                trip_id="t1",
                user_id="anya",
                role="owner",
                joined_at=datetime(2027, 3, 1, 10, 0, tzinfo=timezone.utc),
            ),
            TripMember(
                id="m2",
                trip_id="t1",
                user_id="boris",
                role="member",
                joined_at=datetime(2027, 3, 1, 11, 0, tzinfo=timezone.utc),
            ),
        ]
    )
    db.add(
        Expense(
            id="e1",
            trip_id="t1",
            amount_minor=1000,
            payer_id="m1",
            category_code="food",
            day_id="d1",
            author_id="anya",
        )
    )
    db.add_all(
        [
            ExpenseShare(expense_id="e1", member_id="m1", share_minor=500),
            ExpenseShare(expense_id="e1", member_id="m2", share_minor=500),
        ]
    )
    db.commit()

    response = client.get(BALANCES_URL)

    assert response.status_code == 200, response.text
    balances = response.json()["balances"]
    assert {item["member_id"] for item in balances} == {"m1", "m2"}
    assert {item["name"] for item in balances} == {"m1", "m2"}
