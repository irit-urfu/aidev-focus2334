"""Маршруты среза С-8 «Бюджет, лимиты и сводка» (ФТ-18, ФТ-24, ФТ-25)."""

from datetime import date as date_type

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_session
from app.domain.budget import (
    BudgetDraft,
    CategoryLimitDraft,
    build_summary,
    set_budget,
)


router = APIRouter(tags=["budget"])


class CategoryLimitRequest(BaseModel):
    category_code: str
    limit_minor: int


class BudgetRequest(BaseModel):
    budget_minor: int | None = None
    limits: list[CategoryLimitRequest] = Field(default_factory=list)


class CategoryLimitResponse(BaseModel):
    category_code: str
    limit_minor: int


class BudgetResponse(BaseModel):
    budget_minor: int | None
    limits: list[CategoryLimitResponse]


class CategorySummaryResponse(BaseModel):
    code: str
    limit_minor: int
    spent_minor: int
    left_minor: int


class DayPlanResponse(BaseModel):
    date: date_type
    planned_minor: int


class SummaryResponse(BaseModel):
    budget_minor: int | None
    spent_minor: int
    budget_left_minor: int | None
    categories: list[CategorySummaryResponse]
    day_plan: DayPlanResponse | None
    warnings: list[str]


def _draft(payload: BudgetRequest) -> BudgetDraft:
    return BudgetDraft(
        budget_minor=payload.budget_minor,
        limits=[
            CategoryLimitDraft(
                category_code=item.category_code, limit_minor=item.limit_minor
            )
            for item in payload.limits
        ],
    )


@router.put("/trips/{trip_id}/budget", response_model=BudgetResponse)
def set_budget_endpoint(
    trip_id: str,
    payload: BudgetRequest,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> BudgetResponse:
    set_budget(session, current_user_id, trip_id, _draft(payload))
    return BudgetResponse(
        budget_minor=payload.budget_minor,
        limits=[
            CategoryLimitResponse(
                category_code=item.category_code, limit_minor=item.limit_minor
            )
            for item in payload.limits
        ],
    )


@router.get("/trips/{trip_id}/summary", response_model=SummaryResponse)
def summary_endpoint(
    trip_id: str,
    date: date_type | None = Query(default=None),
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> SummaryResponse:
    summary = build_summary(session, current_user_id, trip_id, date)
    day_plan = None
    if summary.day_plan_minor is not None and summary.day_date is not None:
        day_plan = DayPlanResponse(
            date=summary.day_date, planned_minor=summary.day_plan_minor
        )
    return SummaryResponse(
        budget_minor=summary.budget_minor,
        spent_minor=summary.spent_minor,
        budget_left_minor=summary.budget_left_minor,
        categories=[
            CategorySummaryResponse(
                code=item.code,
                limit_minor=item.limit_minor,
                spent_minor=item.spent_minor,
                left_minor=item.left_minor,
            )
            for item in summary.categories
        ],
        day_plan=day_plan,
        warnings=list(summary.warnings),
    )
