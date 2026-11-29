from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_session
from app.domain.expenses import ExpenseDraft, create_expense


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
    created = create_expense(
        session,
        current_user_id,
        trip_id,
        ExpenseDraft(
            amount_minor=payload.amount_minor,
            payer_member_id=payload.payer_member_id,
            category_code=payload.category_code,
            day=payload.day,
            split_member_ids=payload.split_member_ids,
        ),
    )
    return ExpenseResponse(
        id=created.id,
        amount_minor=created.amount_minor,
        payer_member_id=created.payer_member_id,
        category_code=created.category_code,
        day=created.day,
        shares=[
            ShareResponse(member_id=share.member_id, share_minor=share.share_minor)
            for share in created.shares
        ],
        warnings=[],
    )


@router.patch("/expenses/{expense_id}", response_model=ExpenseResponse)
def update_expense_endpoint(
    expense_id: str,
    payload: ExpenseCreateRequest,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> ExpenseResponse:
    raise HTTPException(status_code=501, detail="not implemented")


@router.delete("/expenses/{expense_id}", status_code=204)
def delete_expense_endpoint(
    expense_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> None:
    raise HTTPException(status_code=501, detail="not implemented")
