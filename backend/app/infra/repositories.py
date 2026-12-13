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


def create_trip(
    session: Session, trip: Trip, owner: TripMember, days: Iterable[Day]
) -> None:
    """Пишет поездку, владельца и дни в одной транзакции (ФТ-1, ФТ-2)."""
    try:
        session.add(trip)
        session.add(owner)
        session.add_all(list(days))
        session.commit()
    except Exception:
        session.rollback()
        raise


def get_trip_members(
    session: Session, trip_id: str
) -> list[tuple[str, str | None, str]]:
    """Состав поездки в порядке joined_at, затем id; имя — из USER.name, если оно есть."""
    rows = session.execute(
        select(TripMember.id, User.name, TripMember.role)
        .outerjoin(User, User.id == TripMember.user_id)
        .where(TripMember.trip_id == trip_id)
        .order_by(TripMember.joined_at, TripMember.id)
    ).all()
    return [(member_id, name, role) for member_id, name, role in rows]


def get_trip_days(session: Session, trip_id: str) -> list[date]:
    """Даты дней поездки по возрастанию (ФТ-2)."""
    days = session.scalars(
        select(Day.date).where(Day.trip_id == trip_id).order_by(Day.date)
    ).all()
    return list(days)


def save_trip(session: Session, trip: Trip) -> None:
    """Сохраняет изменения поездки (ФТ-9, ФТ-34)."""
    try:
        session.add(trip)
        session.commit()
    except Exception:
        session.rollback()
        raise


def member_in_expenses(session: Session, member_id: str) -> bool:
    """True, если участник указан плательщиком или в делении любого расхода (ФТ-30)."""
    as_payer = session.scalar(
        select(func.count())
        .select_from(Expense)
        .where(Expense.payer_id == member_id)
    )
    if as_payer:
        return True
    as_share = session.scalar(
        select(func.count())
        .select_from(ExpenseShare)
        .where(ExpenseShare.member_id == member_id)
    )
    return bool(as_share)


def delete_member(session: Session, member: TripMember) -> None:
    """Удаляет участника из поездки (ФТ-30)."""
    try:
        session.delete(member)
        session.commit()
    except Exception:
        session.rollback()
        raise
