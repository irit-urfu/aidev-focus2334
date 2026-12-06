from collections.abc import Iterable, Sequence
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.infra.models import (
    Category,
    Day,
    Expense,
    ExpenseShare,
    Trip,
    TripMember,
    User,
)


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


def get_member_names(session: Session, trip_id: str) -> list[tuple[str, str]]:
    """Участники поездки в порядке остатка и подсказки: joined_at, затем id."""
    rows = session.execute(
        select(TripMember.id, User.name)
        .join(User, User.id == TripMember.user_id)
        .where(TripMember.trip_id == trip_id)
        .order_by(TripMember.joined_at, TripMember.id)
    ).all()
    return [(member_id, name) for member_id, name in rows]


def get_paid_totals(session: Session, trip_id: str) -> dict[str, int]:
    rows = session.execute(
        select(Expense.payer_id, func.sum(Expense.amount_minor))
        .where(Expense.trip_id == trip_id)
        .group_by(Expense.payer_id)
    ).all()
    return {member_id: int(total or 0) for member_id, total in rows}


def get_share_totals(session: Session, trip_id: str) -> dict[str, int]:
    rows = session.execute(
        select(ExpenseShare.member_id, func.sum(ExpenseShare.share_minor))
        .join(Expense, Expense.id == ExpenseShare.expense_id)
        .where(Expense.trip_id == trip_id)
        .group_by(ExpenseShare.member_id)
    ).all()
    return {member_id: int(total or 0) for member_id, total in rows}


def get_expense(session: Session, expense_id: str) -> Expense | None:
    return session.get(Expense, expense_id)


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


def replace_expense_shares(
    session: Session, expense: Expense, shares: Iterable[ExpenseShare]
) -> None:
    try:
        session.execute(
            delete(ExpenseShare).where(ExpenseShare.expense_id == expense.id)
        )
        session.add(expense)
        session.add_all(list(shares))
        session.commit()
    except Exception:
        session.rollback()
        raise


def delete_expense(session: Session, expense: Expense) -> None:
    try:
        session.execute(
            delete(ExpenseShare).where(ExpenseShare.expense_id == expense.id)
        )
        session.delete(expense)
        session.commit()
    except Exception:
        session.rollback()
        raise
