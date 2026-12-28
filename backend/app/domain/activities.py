"""Домен среза С-7 «Маршрут и активности» (ФТ-15—ФТ-17, ФТ-35)."""

from dataclasses import dataclass
from datetime import date
from uuid import uuid4

from sqlalchemy.orm import Session

from app.domain.errors import ForbiddenError, LimitExceededError, NotFoundError
from app.infra import repositories as repo
from app.infra.models import Activity, utcnow

MAX_ACTIVITIES = 100  # НФТ-12


class ActivityValidationError(Exception):
    """Поле активности не прошло проверку."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


@dataclass(frozen=True)
class ActivityDraft:
    title: str
    time: str | None
    place: str | None
    planned_cost_minor: int
    category_code: str


@dataclass(frozen=True)
class ActivityView:
    id: str
    title: str
    time: str | None
    place: str | None
    planned_cost_minor: int
    category_code: str
    position: int


@dataclass(frozen=True)
class DayView:
    date: date
    planned_minor: int
    activities: list[ActivityView]


def day_plan(costs: list[int]) -> int:
    """План дня — сумма плановых стоимостей активностей (ФТ-17)."""
    return sum(costs)


def _to_view(activity: Activity) -> ActivityView:
    return ActivityView(
        id=activity.id,
        title=activity.title,
        time=activity.time_optional,
        place=activity.place,
        planned_cost_minor=activity.planned_cost_minor,
        category_code=activity.category_code,
        position=activity.position,
    )


def _require_member(session: Session, current_user_id: str, trip_id: str):
    if repo.get_trip(session, trip_id) is None:
        raise NotFoundError()
    member = repo.get_member_for_user(session, trip_id, current_user_id)
    if member is None:
        raise NotFoundError()
    return member


def _validate(session: Session, draft: ActivityDraft) -> None:
    if not draft.title.strip():
        raise ActivityValidationError("title", "Укажите название")
    if draft.planned_cost_minor < 0:
        raise ActivityValidationError(
            "planned_cost_minor", "Стоимость не может быть отрицательной"
        )
    if not repo.category_exists(session, draft.category_code):
        raise ActivityValidationError("category_code", "Категория не найдена")


def get_day(
    session: Session, current_user_id: str, trip_id: str, day_date: date
) -> DayView:
    """Активности дня и план дня участнику (ФТ-17)."""
    _require_member(session, current_user_id, trip_id)
    day = repo.get_day(session, trip_id, day_date)
    if day is None:
        raise NotFoundError()
    activities = [_to_view(item) for item in repo.list_activities(session, day.id)]
    return DayView(
        date=day.date,
        planned_minor=day_plan([item.planned_cost_minor for item in activities]),
        activities=activities,
    )


def add_activity(
    session: Session,
    current_user_id: str,
    trip_id: str,
    day_date: date,
    draft: ActivityDraft,
) -> ActivityView:
    """Участник добавляет активность в день (ФТ-15)."""
    _require_member(session, current_user_id, trip_id)
    day = repo.get_day(session, trip_id, day_date)
    if day is None:
        raise NotFoundError()
    _validate(session, draft)
    if repo.count_activities(session, trip_id) >= MAX_ACTIVITIES:
        raise LimitExceededError()

    activity = Activity(
        id=str(uuid4()),
        day_id=day.id,
        author_id=current_user_id,
        title=draft.title.strip(),
        time_optional=draft.time,
        place=draft.place,
        planned_cost_minor=draft.planned_cost_minor,
        category_code=draft.category_code,
        position=repo.next_activity_position(session, day.id),
    )
    repo.save_activity(session, activity)
    return _to_view(activity)


def reorder_activities(
    session: Session,
    current_user_id: str,
    trip_id: str,
    day_date: date,
    activity_ids: list[str],
) -> list[ActivityView]:
    """Сохраняет ручной порядок активностей дня (ФТ-16)."""
    _require_member(session, current_user_id, trip_id)
    day = repo.get_day(session, trip_id, day_date)
    if day is None:
        raise NotFoundError()

    existing = repo.list_activities(session, day.id)
    existing_ids = [item.id for item in existing]
    if len(set(activity_ids)) != len(activity_ids) or sorted(existing_ids) != sorted(
        activity_ids
    ):
        raise ActivityValidationError(
            "activity_ids", "Список активностей не совпадает с днём"
        )

    by_id = {item.id: item for item in existing}
    ordered: list[Activity] = []
    for index, activity_id in enumerate(activity_ids):
        activity = by_id[activity_id]
        activity.position = index
        ordered.append(activity)
    repo.save_activities(session, ordered)
    return [_to_view(item) for item in ordered]


def update_activity(
    session: Session,
    current_user_id: str,
    activity_id: str,
    draft: ActivityDraft,
) -> ActivityView:
    """Автор или владелец меняет поля активности; день не меняется (ФТ-35, ФТ-34)."""
    activity = repo.get_activity(session, activity_id)
    if activity is None:
        raise NotFoundError()
    day = repo.get_day_by_id(session, activity.day_id)
    if day is None:
        raise NotFoundError()

    member = repo.get_member_for_user(session, day.trip_id, current_user_id)
    if member is None:
        raise NotFoundError()
    if member.role != "owner" and activity.author_id != current_user_id:
        raise ForbiddenError()

    _validate(session, draft)

    activity.title = draft.title.strip()
    activity.time_optional = draft.time
    activity.place = draft.place
    activity.planned_cost_minor = draft.planned_cost_minor
    activity.category_code = draft.category_code
    activity.updated_at = utcnow()
    activity.version = (activity.version or 0) + 1
    repo.save_activity(session, activity)
    return _to_view(activity)
