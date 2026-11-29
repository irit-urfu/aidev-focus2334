from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from uuid import uuid4

from sqlalchemy.orm import Session

from app.domain.money_split import SplitShare, split_equally
from app.infra import repositories as repo
from app.infra.models import Expense, ExpenseShare, utcnow


class ExpenseError(Exception):
    """Базовая ошибка сценария создания расхода."""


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

    if repo.get_member(session, trip_id, draft.payer_member_id) is None:
        raise ExpenseValidationError(
            "payer_member_id", "Плательщик должен быть участником поездки"
        )

    split_members = repo.get_members_by_ids(
        session, trip_id, draft.split_member_ids
    )
    found_ids = {member.id for member in split_members}
    if any(member_id not in found_ids for member_id in draft.split_member_ids):
        raise ExpenseValidationError(
            "split_member_ids", "Участник деления не входит в поездку"
        )

    day = repo.get_day(session, trip_id, draft.day)
    if day is None or not (trip.start_date <= draft.day <= trip.end_date):
        raise ExpenseValidationError("day", "День расхода вне диапазона поездки")

    if not repo.category_exists(session, draft.category_code):
        raise ExpenseValidationError("category_code", "Категория не найдена")

    ordered_members = sorted(split_members, key=lambda member: (member.joined_at, member.id))
    shares = split_equally(
        draft.amount_minor,
        [member.id for member in ordered_members],
        draft.payer_member_id,
    )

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
    share_rows = [
        ExpenseShare(
            expense_id=expense_id,
            member_id=share.member_id,
            share_minor=share.share_minor,
        )
        for share in shares
    ]
    repo.save_expense(session, expense, share_rows)

    return CreatedExpense(
        id=expense_id,
        amount_minor=draft.amount_minor,
        payer_member_id=draft.payer_member_id,
        category_code=draft.category_code,
        day=draft.day,
        shares=shares,
    )


def calculate_shares(
    amount_minor: int,
    members: Sequence[object],
    payer_id: str,
) -> list[SplitShare]:
    """Пересчитывает доли тем же правилом, что и создание расхода."""
    raise NotImplementedError("пересчёт долей ещё не реализован")


def update_expense(
    session: Session,
    current_user_id: str,
    expense_id: str,
    draft: ExpenseDraft,
) -> CreatedExpense:
    """Меняет расход и заменяет доли в одной транзакции (ФТ-22, ФТ-34)."""
    raise NotImplementedError("изменение расхода ещё не реализовано")


def delete_expense(
    session: Session,
    current_user_id: str,
    expense_id: str,
) -> None:
    """Удаляет расход и его доли в одной транзакции (ФТ-23)."""
    raise NotImplementedError("удаление расхода ещё не реализовано")
