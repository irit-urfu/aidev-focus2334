from collections.abc import Iterable, Sequence
from datetime import date

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.infra.models import (
    Activity,
    Category,
    CategoryLimit,
    Day,
    Expense,
    ExpenseShare,
    Invitation,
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
    """Участники поездки в порядке остатка и подсказки: joined_at, затем id.

    Имя берётся из `USER.name`; если строки пользователя нет, подставляется id
    участника — участник не теряется в балансах (ФТ-26).
    """
    rows = session.execute(
        select(TripMember.id, User.name)
        .outerjoin(User, User.id == TripMember.user_id)
        .where(TripMember.trip_id == trip_id)
        .order_by(TripMember.joined_at, TripMember.id)
    ).all()
    return [(member_id, name or member_id) for member_id, name in rows]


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


def count_expenses(session: Session, trip_id: str) -> int:
    """Число расходов поездки (НФТ-12)."""
    return int(
        session.scalar(
            select(func.count())
            .select_from(Expense)
            .where(Expense.trip_id == trip_id)
        )
        or 0
    )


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


def count_members(session: Session, trip_id: str) -> int:
    """Число участников поездки (ФТ-6, НФТ-12)."""
    return int(
        session.scalar(
            select(func.count())
            .select_from(TripMember)
            .where(TripMember.trip_id == trip_id)
        )
        or 0
    )


def add_member(session: Session, member: TripMember) -> None:
    """Добавляет участника в поездку (ФТ-5, ФТ-7)."""
    try:
        session.add(member)
        session.commit()
    except Exception:
        session.rollback()
        raise


def save_invitation(session: Session, invitation: Invitation) -> None:
    """Сохраняет приглашение (ФТ-3)."""
    try:
        session.add(invitation)
        session.commit()
    except Exception:
        session.rollback()
        raise


def get_invitation_by_hash(session: Session, token_hash: str) -> Invitation | None:
    """Ищет приглашение по хешу токена (ФТ-5—ФТ-8)."""
    return session.scalar(
        select(Invitation).where(Invitation.token_hash == token_hash)
    )


def revoke_active_invitations(session: Session, trip_id: str, now) -> int:
    """Отзывает активные приглашения поездки; возвращает число отозванных (ФТ-3, ФТ-4)."""
    result = session.execute(
        update(Invitation)
        .where(Invitation.trip_id == trip_id, Invitation.status == "active")
        .values(status="revoked", revoked_at=now)
    )
    session.commit()
    return int(result.rowcount or 0)


def get_day_by_id(session: Session, day_id: str) -> Day | None:
    return session.get(Day, day_id)


def list_activities(session: Session, day_id: str) -> list[Activity]:
    """Активности дня по возрастанию ручного порядка (ФТ-16, ФТ-17)."""
    return list(
        session.scalars(
            select(Activity)
            .where(Activity.day_id == day_id)
            .order_by(Activity.position, Activity.id)
        ).all()
    )


def get_activity(session: Session, activity_id: str) -> Activity | None:
    return session.get(Activity, activity_id)


def next_activity_position(session: Session, day_id: str) -> int:
    """Следующая позиция в конце дня (ФТ-15)."""
    current = session.scalar(
        select(func.max(Activity.position)).where(Activity.day_id == day_id)
    )
    return int(current) + 1 if current is not None else 0


def count_activities(session: Session, trip_id: str) -> int:
    """Число активностей поездки (НФТ-12)."""
    return int(
        session.scalar(
            select(func.count())
            .select_from(Activity)
            .join(Day, Day.id == Activity.day_id)
            .where(Day.trip_id == trip_id)
        )
        or 0
    )


def save_activity(session: Session, activity: Activity) -> None:
    """Сохраняет активность (ФТ-15, ФТ-35)."""
    try:
        session.add(activity)
        session.commit()
    except Exception:
        session.rollback()
        raise


def save_activities(session: Session, activities: list[Activity]) -> None:
    """Сохраняет изменения порядка активностей в одной транзакции (ФТ-16)."""
    try:
        session.add_all(activities)
        session.commit()
    except Exception:
        session.rollback()
        raise


def list_categories(session: Session) -> list[tuple[str, str]]:
    """Справочник категорий (ФТ-15)."""
    rows = session.execute(
        select(Category.code, Category.title).order_by(Category.code)
    ).all()
    return [(code, title) for code, title in rows]


def trip_spent_total(session: Session, trip_id: str) -> int:
    """Сумма фактических расходов поездки (ФТ-24)."""
    total = session.scalar(
        select(func.coalesce(func.sum(Expense.amount_minor), 0)).where(
            Expense.trip_id == trip_id
        )
    )
    return int(total or 0)


def get_spent_by_category(session: Session, trip_id: str) -> dict[str, int]:
    """Фактические расходы поездки по категориям (ФТ-24)."""
    rows = session.execute(
        select(Expense.category_code, func.sum(Expense.amount_minor))
        .where(Expense.trip_id == trip_id)
        .group_by(Expense.category_code)
    ).all()
    return {code: int(total or 0) for code, total in rows}


def get_category_limits(session: Session, trip_id: str) -> list[tuple[str, int]]:
    """Лимиты категорий поездки (ФТ-18, ФТ-24)."""
    rows = session.execute(
        select(CategoryLimit.category_code, CategoryLimit.limit_minor)
        .where(CategoryLimit.trip_id == trip_id)
        .order_by(CategoryLimit.category_code)
    ).all()
    return [(code, int(limit)) for code, limit in rows]


def get_category_titles(session: Session) -> dict[str, str]:
    """Названия категорий справочника (ФТ-25)."""
    rows = session.execute(select(Category.code, Category.title)).all()
    return {code: title for code, title in rows}


def sum_day_plan(session: Session, day_id: str) -> int:
    """План дня — сумма плановых стоимостей активностей дня (ФТ-17, ФТ-24)."""
    total = session.scalar(
        select(func.coalesce(func.sum(Activity.planned_cost_minor), 0)).where(
            Activity.day_id == day_id
        )
    )
    return int(total or 0)


def save_budget(
    session: Session, trip: Trip, limits: list[tuple[str, int]]
) -> None:
    """Сохраняет бюджет поездки и лимиты категорий в одной транзакции (ФТ-18)."""
    try:
        session.add(trip)
        session.execute(delete(CategoryLimit).where(CategoryLimit.trip_id == trip.id))
        session.add_all(
            [
                CategoryLimit(
                    trip_id=trip.id, category_code=code, limit_minor=limit
                )
                for code, limit in limits
            ]
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
