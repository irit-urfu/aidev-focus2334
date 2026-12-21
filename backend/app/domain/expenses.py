from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from uuid import uuid4

from sqlalchemy.orm import Session

from app.domain import budget as budget_domain
from app.domain.errors import ForbiddenError, LimitExceededError, NotFoundError
from app.domain.money_split import SplitShare, split_equally
from app.infra import repositories as repo
from app.infra.models import Day, Expense, ExpenseShare, Trip, TripMember, utcnow

MAX_EXPENSES = 500  # НФТ-12


class ExpenseError(Exception):
    """Базовая ошибка сценария расхода."""


class ExpenseNotFoundError(ExpenseError):
    """Поездка не найдена или пользователь не участник (ФТ-32)."""


class ExpenseValidationError(ExpenseError):
    """Поле расхода не прошло проверку."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


@dataclass(frozen=True)
class ExpenseDraft:
    amount_minor: int
    payer_member_id: str
    category_code: str
    day: date
    split_member_ids: list[str]


@dataclass(frozen=True)
class CreatedExpense:
    id: str
    amount_minor: int
    payer_member_id: str
    category_code: str
    day: date
    shares: list[SplitShare]
    warnings: list[str]


def calculate_shares(
    amount_minor: int,
    members: Sequence[TripMember],
    payer_id: str,
) -> list[SplitShare]:
    """Считает доли тем же правилом, что и создание расхода (ФТ-20, ФТ-21)."""
    ordered_members = sorted(members, key=lambda member: (member.joined_at, member.id))
    return split_equally(
        amount_minor,
        [member.id for member in ordered_members],
        payer_id,
    )


def _validate_draft(
    session: Session,
    trip: Trip,
    draft: ExpenseDraft,
) -> tuple[Day, list[SplitShare]]:
    if draft.amount_minor <= 0:
        raise ExpenseValidationError("amount_minor", "Сумма должна быть больше 0")
    if not draft.split_member_ids:
        raise ExpenseValidationError(
            "split_member_ids", "Выберите хотя бы одного участника деления"
        )
    if len(set(draft.split_member_ids)) != len(draft.split_member_ids):
        raise ExpenseValidationError(
            "split_member_ids", "Участник деления указан дважды"
        )

    if repo.get_member(session, trip.id, draft.payer_member_id) is None:
        raise ExpenseValidationError(
            "payer_member_id", "Плательщик должен быть участником поездки"
        )

    split_members = repo.get_members_by_ids(
        session, trip.id, draft.split_member_ids
    )
    found_ids = {member.id for member in split_members}
    if any(member_id not in found_ids for member_id in draft.split_member_ids):
        raise ExpenseValidationError(
            "split_member_ids", "Участник деления не входит в поездку"
        )

    day = repo.get_day(session, trip.id, draft.day)
    if day is None or not (trip.start_date <= draft.day <= trip.end_date):
        raise ExpenseValidationError("day", "День расхода вне диапазона поездки")

    if not repo.category_exists(session, draft.category_code):
        raise ExpenseValidationError("category_code", "Категория не найдена")

    shares = calculate_shares(
        draft.amount_minor, split_members, draft.payer_member_id
    )
    return day, shares


def _share_rows(expense_id: str, shares: Sequence[SplitShare]) -> list[ExpenseShare]:
    return [
        ExpenseShare(
            expense_id=expense_id,
            member_id=share.member_id,
            share_minor=share.share_minor,
        )
        for share in shares
    ]


def create_expense(
    session: Session,
    current_user_id: str,
    trip_id: str,
    draft: ExpenseDraft,
) -> CreatedExpense:
    trip = repo.get_trip(session, trip_id)
    if trip is None:
        raise ExpenseNotFoundError()

    if repo.get_member_for_user(session, trip_id, current_user_id) is None:
        raise ExpenseNotFoundError()

    day, shares = _validate_draft(session, trip, draft)
    if repo.count_expenses(session, trip_id) >= MAX_EXPENSES:
        raise LimitExceededError("В поездке не может быть больше 500 расходов")

    expense_id = str(uuid4())
    expense = Expense(
        id=expense_id,
        trip_id=trip_id,
        amount_minor=draft.amount_minor,
        payer_id=draft.payer_member_id,
        category_code=draft.category_code,
        day_id=day.id,
        author_id=current_user_id,
    )
    repo.save_expense(session, expense, _share_rows(expense_id, shares))

    return CreatedExpense(
        id=expense_id,
        amount_minor=draft.amount_minor,
        payer_member_id=draft.payer_member_id,
        category_code=draft.category_code,
        day=draft.day,
        shares=shares,
        warnings=budget_domain.trip_warnings(session, trip_id),
    )


def _get_expense_for_user(
    session: Session,
    current_user_id: str,
    expense_id: str,
) -> tuple[Expense, Trip]:
    expense = repo.get_expense(session, expense_id)
    if expense is None:
        raise NotFoundError()

    trip = repo.get_trip(session, expense.trip_id)
    if trip is None:
        raise NotFoundError()

    member = repo.get_member_for_user(session, expense.trip_id, current_user_id)
    if member is None:
        raise NotFoundError()

    if member.role != "owner" and expense.author_id != current_user_id:
        raise ForbiddenError()

    return expense, trip


def update_expense(
    session: Session,
    current_user_id: str,
    expense_id: str,
    draft: ExpenseDraft,
) -> CreatedExpense:
    """Меняет расход и заменяет доли в одной транзакции (ФТ-22, ФТ-34)."""
    expense, trip = _get_expense_for_user(session, current_user_id, expense_id)
    day, shares = _validate_draft(session, trip, draft)

    expense.amount_minor = draft.amount_minor
    expense.payer_id = draft.payer_member_id
    expense.category_code = draft.category_code
    expense.day_id = day.id
    expense.updated_at = utcnow()
    expense.version = (expense.version or 0) + 1
    repo.replace_expense_shares(session, expense, _share_rows(expense.id, shares))

    return CreatedExpense(
        id=expense.id,
        amount_minor=draft.amount_minor,
        payer_member_id=draft.payer_member_id,
        category_code=draft.category_code,
        day=draft.day,
        shares=shares,
        warnings=budget_domain.trip_warnings(session, expense.trip_id),
    )


def delete_expense(
    session: Session,
    current_user_id: str,
    expense_id: str,
) -> None:
    """Удаляет расход и его доли в одной транзакции (ФТ-23)."""
    expense, _ = _get_expense_for_user(session, current_user_id, expense_id)
    repo.delete_expense(session, expense)
