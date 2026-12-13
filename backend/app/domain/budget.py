"""Домен среза С-8 «Бюджет, лимиты и сводка» (ФТ-18, ФТ-24, ФТ-25)."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.domain.errors import ForbiddenError, NotFoundError
from app.infra import repositories as repo

BUDGET_WARNING = "Фактические расходы превышают бюджет поездки"


class BudgetValidationError(Exception):
    """Значение бюджета или лимита не прошло проверку."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


@dataclass(frozen=True)
class CategoryLimitDraft:
    category_code: str
    limit_minor: int


@dataclass(frozen=True)
class BudgetDraft:
    budget_minor: int | None
    limits: list[CategoryLimitDraft]


@dataclass(frozen=True)
class CategorySummary:
    code: str
    limit_minor: int
    spent_minor: int
    left_minor: int


@dataclass(frozen=True)
class Summary:
    budget_minor: int | None
    spent_minor: int
    budget_left_minor: int | None
    categories: list[CategorySummary]
    day_plan_minor: int | None
    day_date: date | None
    warnings: list[str]


def validate_amount(value: object, field: str = "budget_minor") -> int:
    """Только целое неотрицательное значение в минорных единицах (ФТ-18)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise BudgetValidationError(field, "Сумма должна быть целым числом")
    if value < 0:
        raise BudgetValidationError(field, "Сумма не может быть отрицательной")
    return value


def budget_left(budget_minor: int | None, spent_minor: int) -> int | None:
    """Остаток общего бюджета по факту `B − F` (ФТ-24)."""
    if budget_minor is None:
        return None
    return budget_minor - spent_minor


def category_left(limit_minor: int, spent_minor: int) -> int:
    """Остаток лимита категории `L_c − F_c` (ФТ-24)."""
    return limit_minor - spent_minor


def _warnings(
    session: Session,
    budget_minor: int | None,
    spent_minor: int,
    limits: list[tuple[str, int]],
    spent_by_category: dict[str, int],
) -> list[str]:
    result: list[str] = []
    if budget_minor is not None and spent_minor > budget_minor:
        result.append(BUDGET_WARNING)
    titles = repo.get_category_titles(session)
    for code, limit_minor in limits:
        if spent_by_category.get(code, 0) > limit_minor:
            result.append(f"Превышен лимит категории «{titles.get(code, code)}»")
    return result


def trip_warnings(session: Session, trip_id: str) -> list[str]:
    """Предупреждения о превышении бюджета и лимитов (ФТ-25, БП-6)."""
    trip = repo.get_trip(session, trip_id)
    if trip is None:
        return []
    return _warnings(
        session,
        trip.budget_minor,
        repo.trip_spent_total(session, trip_id),
        repo.get_category_limits(session, trip_id),
        repo.get_spent_by_category(session, trip_id),
    )


def _require_owner(session: Session, current_user_id: str, trip_id: str):
    trip = repo.get_trip(session, trip_id)
    if trip is None:
        raise NotFoundError()
    member = repo.get_member_for_user(session, trip_id, current_user_id)
    if member is None:
        raise NotFoundError()
    if member.role != "owner":
        raise ForbiddenError()
    return trip


def set_budget(
    session: Session, current_user_id: str, trip_id: str, draft: BudgetDraft
) -> None:
    """Владелец задаёт бюджет и лимиты категорий (ФТ-18, ФТ-9)."""
    trip = _require_owner(session, current_user_id, trip_id)

    if draft.budget_minor is not None:
        validate_amount(draft.budget_minor, "budget_minor")

    limits: list[tuple[str, int]] = []
    for item in draft.limits:
        validate_amount(item.limit_minor, "limit_minor")
        if not repo.category_exists(session, item.category_code):
            raise BudgetValidationError("category_code", "Категория не найдена")
        limits.append((item.category_code, item.limit_minor))

    trip.budget_minor = draft.budget_minor
    repo.save_budget(session, trip, limits)


def build_summary(
    session: Session,
    current_user_id: str,
    trip_id: str,
    day_date: date | None = None,
) -> Summary:
    """Показатели сводки и предупреждения участнику поездки (ФТ-24, ФТ-25)."""
    trip = repo.get_trip(session, trip_id)
    if trip is None:
        raise NotFoundError()
    if repo.get_member_for_user(session, trip_id, current_user_id) is None:
        raise NotFoundError()

    spent_minor = repo.trip_spent_total(session, trip_id)
    limits = repo.get_category_limits(session, trip_id)
    spent_by_category = repo.get_spent_by_category(session, trip_id)

    categories = [
        CategorySummary(
            code=code,
            limit_minor=limit_minor,
            spent_minor=spent_by_category.get(code, 0),
            left_minor=category_left(limit_minor, spent_by_category.get(code, 0)),
        )
        for code, limit_minor in limits
    ]

    if day_date is None:
        days = repo.get_trip_days(session, trip_id)
        day_date = days[0] if days else None

    day_plan_minor: int | None = None
    if day_date is not None:
        day = repo.get_day(session, trip_id, day_date)
        if day is not None:
            day_plan_minor = repo.sum_day_plan(session, day.id)

    return Summary(
        budget_minor=trip.budget_minor,
        spent_minor=spent_minor,
        budget_left_minor=budget_left(trip.budget_minor, spent_minor),
        categories=categories,
        day_plan_minor=day_plan_minor,
        day_date=day_date if day_plan_minor is not None else None,
        warnings=_warnings(
            session, trip.budget_minor, spent_minor, limits, spent_by_category
        ),
    )
