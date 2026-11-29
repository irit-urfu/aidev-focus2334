from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_session


router = APIRouter(tags=["balances"])

SETTLEMENT_NOTE = "Только предложение — платите сами, сервис не проводит платежи"


class BalanceItem(BaseModel):
    member_id: str
    name: str
    paid_minor: int
    shares_minor: int
    balance_minor: int


class BalancesResponse(BaseModel):
    balances: list[BalanceItem]


class TransferItem(BaseModel):
    from_member_id: str
    to_member_id: str
    amount_minor: int


class SettlementResponse(BaseModel):
    transfers: list[TransferItem]
    note: str = SETTLEMENT_NOTE


@router.get(
    "/trips/{trip_id}/balances",
    response_model=BalancesResponse,
)
def get_balances(
    trip_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> BalancesResponse:
    raise HTTPException(status_code=501, detail="not implemented")


@router.get(
    "/trips/{trip_id}/settlement",
    response_model=SettlementResponse,
)
def get_settlement(
    trip_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> SettlementResponse:
    raise HTTPException(status_code=501, detail="not implemented")
