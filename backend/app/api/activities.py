"""Маршруты среза С-7 «Маршрут и активности» (ФТ-15—ФТ-17, ФТ-35)."""

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_session
from app.domain.activities import (
    ActivityDraft,
    ActivityView,
    DayView,
    add_activity,
    get_day,
    reorder_activities,
    update_activity,
)
from app.infra import repositories as repo


router = APIRouter(tags=["activities"])


class ActivityRequest(BaseModel):
    title: str
    time: str | None = None
    place: str | None = None
    planned_cost_minor: int
    category_code: str


class ActivityResponse(BaseModel):
    id: str
    title: str
    time: str | None
    place: str | None
    planned_cost_minor: int
    category_code: str
    position: int


class DayResponse(BaseModel):
    date: date
    planned_minor: int
    activities: list[ActivityResponse]


class OrderRequest(BaseModel):
    activity_ids: list[str]


class OrderResponse(BaseModel):
    activities: list[ActivityResponse]


class CategoryItem(BaseModel):
    code: str
    title: str


class CategoriesResponse(BaseModel):
    categories: list[CategoryItem]


def _draft(payload: ActivityRequest) -> ActivityDraft:
    return ActivityDraft(
        title=payload.title,
        time=payload.time,
        place=payload.place,
        planned_cost_minor=payload.planned_cost_minor,
        category_code=payload.category_code,
    )


def _response(view: ActivityView) -> ActivityResponse:
    return ActivityResponse(
        id=view.id,
        title=view.title,
        time=view.time,
        place=view.place,
        planned_cost_minor=view.planned_cost_minor,
        category_code=view.category_code,
        position=view.position,
    )


def _day_response(view: DayView) -> DayResponse:
    return DayResponse(
        date=view.date,
        planned_minor=view.planned_minor,
        activities=[_response(item) for item in view.activities],
    )


@router.get("/categories", response_model=CategoriesResponse)
def list_categories_endpoint(
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> CategoriesResponse:
    return CategoriesResponse(
        categories=[
            CategoryItem(code=code, title=title)
            for code, title in repo.list_categories(session)
        ]
    )


@router.post(
    "/trips/{trip_id}/days/{day}/activities",
    response_model=ActivityResponse,
    status_code=201,
)
def add_activity_endpoint(
    trip_id: str,
    day: date,
    payload: ActivityRequest,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> ActivityResponse:
    view = add_activity(session, current_user_id, trip_id, day, _draft(payload))
    return _response(view)


@router.get("/trips/{trip_id}/days/{day}", response_model=DayResponse)
def get_day_endpoint(
    trip_id: str,
    day: date,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> DayResponse:
    view = get_day(session, current_user_id, trip_id, day)
    return _day_response(view)


@router.put(
    "/trips/{trip_id}/days/{day}/activities/order",
    response_model=OrderResponse,
)
def reorder_activities_endpoint(
    trip_id: str,
    day: date,
    payload: OrderRequest,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> OrderResponse:
    views = reorder_activities(
        session, current_user_id, trip_id, day, payload.activity_ids
    )
    return OrderResponse(activities=[_response(item) for item in views])


@router.patch("/activities/{activity_id}", response_model=ActivityResponse)
def update_activity_endpoint(
    activity_id: str,
    payload: ActivityRequest,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> ActivityResponse:
    view = update_activity(session, current_user_id, activity_id, _draft(payload))
    return _response(view)
