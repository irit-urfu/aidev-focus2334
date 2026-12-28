from datetime import date

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_session
from app.domain.expenses import (
    CreatedExpense,
    ExpenseDraft,
    create_expense,
    delete_expense,
    update_expense,
)


router = APIRouter(tags=["expenses"])


class ExpenseCreateRequest(BaseModel):
    amount_minor: int
    payer_member_id: str
    category_code: str
    day: date
    split_member_ids: list[str]


class ShareResponse(BaseModel):
    member_id: str
    share_minor: int


class ExpenseResponse(BaseModel):
    id: str
    amount_minor: int
    payer_member_id: str
    category_code: str
    day: date
    shares: list[ShareResponse]
    warnings: list[str] = Field(default_factory=list)


def _draft(payload: ExpenseCreateRequest) -> ExpenseDraft:
    return ExpenseDraft(
        amount_minor=payload.amount_minor,
        payer_member_id=payload.payer_member_id,
        category_code=payload.category_code,
        day=payload.day,
        split_member_ids=payload.split_member_ids,
    )


def _response(expense: CreatedExpense) -> ExpenseResponse:
    return ExpenseResponse(
        id=expense.id,
        amount_minor=expense.amount_minor,
        payer_member_id=expense.payer_member_id,
        category_code=expense.category_code,
        day=expense.day,
        shares=[
            ShareResponse(member_id=share.member_id, share_minor=share.share_minor)
            for share in expense.shares
        ],
        warnings=list(expense.warnings),
    )


@router.post(
    "/trips/{trip_id}/expenses",
    response_model=ExpenseResponse,
    status_code=201,
)
def create_expense_endpoint(
    trip_id: str,
    payload: ExpenseCreateRequest,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> ExpenseResponse:
    created = create_expense(session, current_user_id, trip_id, _draft(payload))
    return _response(created)


@router.patch("/expenses/{expense_id}", response_model=ExpenseResponse)
def update_expense_endpoint(
    expense_id: str,
    payload: ExpenseCreateRequest,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> ExpenseResponse:
    updated = update_expense(session, current_user_id, expense_id, _draft(payload))
    return _response(updated)


@router.delete("/expenses/{expense_id}", status_code=204)
def delete_expense_endpoint(
    expense_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> Response:
    delete_expense(session, current_user_id, expense_id)
    return Response(status_code=204)
