from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_session
from app.domain.balances import Balance, compute_balances
from app.domain.errors import NotFoundError
from app.domain.settlement import build_settlement
from app.infra import repositories as repo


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


def _load_balances(
    session: Session, trip_id: str, current_user_id: str
) -> list[Balance]:
    if repo.get_trip(session, trip_id) is None:
        raise NotFoundError()
    if repo.get_member_for_user(session, trip_id, current_user_id) is None:
        raise NotFoundError()

    members = repo.get_member_names(session, trip_id)
    paid = repo.get_paid_totals(session, trip_id)
    shares = repo.get_share_totals(session, trip_id)
    return compute_balances(members, paid, shares)


@router.get(
    "/trips/{trip_id}/balances",
    response_model=BalancesResponse,
)
def get_balances(
    trip_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> BalancesResponse:
    balances = _load_balances(session, trip_id, current_user_id)
    return BalancesResponse(
        balances=[
            BalanceItem(
                member_id=balance.member_id,
                name=balance.name,
                paid_minor=balance.paid_minor,
                shares_minor=balance.shares_minor,
                balance_minor=balance.balance_minor,
            )
            for balance in balances
        ]
    )


@router.get(
    "/trips/{trip_id}/settlement",
    response_model=SettlementResponse,
)
def get_settlement(
    trip_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> SettlementResponse:
    balances = _load_balances(session, trip_id, current_user_id)
    transfers = build_settlement(
        [(balance.member_id, balance.balance_minor) for balance in balances]
    )
    return SettlementResponse(
        transfers=[
            TransferItem(
                from_member_id=transfer.from_member_id,
                to_member_id=transfer.to_member_id,
                amount_minor=transfer.amount_minor,
            )
            for transfer in transfers
        ]
    )
