"""Маршруты среза С-6 «Приглашения и участники» (ФТ-3—ФТ-8)."""

from datetime import datetime

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_session
from app.domain import invitations as invitations_domain


router = APIRouter(tags=["invitations"])


class InvitationResponse(BaseModel):
    token: str
    expires_at: datetime


class AcceptedInvitationResponse(BaseModel):
    trip_id: str
    member_id: str
    role: str


def _rate_key(request: Request, user_id: str) -> str:
    host = request.client.host if request.client else "unknown"
    return f"{host}:{user_id}"


@router.post(
    "/trips/{trip_id}/invitations",
    response_model=InvitationResponse,
    status_code=201,
)
def issue_invitation_endpoint(
    trip_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> InvitationResponse:
    issued = invitations_domain.issue_invitation(session, current_user_id, trip_id)
    return InvitationResponse(token=issued.token, expires_at=issued.expires_at)


@router.delete("/trips/{trip_id}/invitations/current", status_code=204)
def revoke_invitation_endpoint(
    trip_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> Response:
    invitations_domain.revoke_invitation(session, current_user_id, trip_id)
    return Response(status_code=204)


@router.post("/invitations/{token}/accept", response_model=AcceptedInvitationResponse)
def accept_invitation_endpoint(
    token: str,
    request: Request,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> AcceptedInvitationResponse:
    invitations_domain.check_rate_limit(_rate_key(request, current_user_id))
    accepted = invitations_domain.accept_invitation(session, current_user_id, token)
    return AcceptedInvitationResponse(
        trip_id=accepted.trip_id,
        member_id=accepted.member_id,
        role=accepted.role,
    )
