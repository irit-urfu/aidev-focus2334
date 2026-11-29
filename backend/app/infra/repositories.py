from collections.abc import Iterable, Sequence
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infra.models import Category, Day, Expense, ExpenseShare, Trip, TripMember


def get_trip(session: Session, trip_id: str) -> Trip | None:
    return session.get(Trip, trip_id)


def get_member_for_user(
    session: Session, trip_id: str, user_id: str
) -> TripMember | None:
    return session.scalar(
        select(TripMember).where(
            TripMember.trip_id == trip_id, TripMember.user_id == user_id
        )
    )


def get_member(session: Session, trip_id: str, member_id: str) -> TripMember | None:
    return session.scalar(
        select(TripMember).where(
            TripMember.trip_id == trip_id, TripMember.id == member_id
        )
    )


def get_members_by_ids(
    session: Session, trip_id: str, member_ids: Sequence[str]
) -> list[TripMember]:
    if not member_ids:
        return []
    members = session.scalars(
        select(TripMember).where(
            TripMember.trip_id == trip_id, TripMember.id.in_(member_ids)
        )
    ).all()
    return list(members)


def get_day(session: Session, trip_id: str, day: date) -> Day | None:
    return session.scalar(
        select(Day).where(Day.trip_id == trip_id, Day.date == day)
    )


def category_exists(session: Session, code: str) -> bool:
    return session.get(Category, code) is not None


def save_expense(
    session: Session, expense: Expense, shares: Iterable[ExpenseShare]
) -> None:
    try:
        session.add(expense)
        session.add_all(list(shares))
        session.commit()
    except Exception:
        session.rollback()
        raise
