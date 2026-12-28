"""Маршруты эпика С-4 «Создание поездки и дней» (ФТ-1, ФТ-2, ФТ-32)."""

from datetime import date

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_id, get_session
from app.domain.trips import (
    CreatedTrip,
    TripDraft,
    TripUpdateDraft,
    TripView,
    create_trip,
    leave_trip,
    load_trip_for_user,
    update_trip,
)


router = APIRouter(tags=["trips"])


class TripCreateRequest(BaseModel):
    title: str
    destination: str
    start_date: date
    end_date: date
    currency: str


class TripResponse(BaseModel):
    id: str
    title: str
    destination: str
    start_date: date
    end_date: date
    currency: str
    owner_member_id: str
    members_count: int
    days_count: int


class TripMemberItem(BaseModel):
    member_id: str
    name: str
    role: str


class TripDetailResponse(TripResponse):
    members: list[TripMemberItem]
    days: list[date]


class TripUpdateRequest(BaseModel):
    title: str


def _draft(payload: TripCreateRequest) -> TripDraft:
    return TripDraft(
        title=payload.title,
        destination=payload.destination,
        start_date=payload.start_date,
        end_date=payload.end_date,
        currency=payload.currency,
    )


def _view_response(view: TripView) -> TripResponse:
    return TripResponse(
        id=view.id,
        title=view.title,
        destination=view.destination,
        start_date=view.start_date,
        end_date=view.end_date,
        currency=view.currency,
        owner_member_id=view.owner_member_id,
        members_count=view.members_count,
        days_count=view.days_count,
    )


def _created_response(created: CreatedTrip) -> TripResponse:
    return TripResponse(
        id=created.id,
        title=created.title,
        destination=created.destination,
        start_date=created.start_date,
        end_date=created.end_date,
        currency=created.currency,
        owner_member_id=created.owner_member_id,
        members_count=created.members_count,
        days_count=created.days_count,
    )


@router.post("/trips", response_model=TripResponse, status_code=201)
def create_trip_endpoint(
    payload: TripCreateRequest,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> TripResponse:
    created = create_trip(session, current_user_id, _draft(payload))
    return _created_response(created)


@router.patch("/trips/{trip_id}", response_model=TripResponse)
def update_trip_endpoint(
    trip_id: str,
    payload: TripUpdateRequest,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> TripResponse:
    view = update_trip(
        session, current_user_id, trip_id, TripUpdateDraft(title=payload.title)
    )
    return _view_response(view)


@router.delete("/trips/{trip_id}/members/me", status_code=204)
def leave_trip_endpoint(
    trip_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> Response:
    leave_trip(session, current_user_id, trip_id)
    return Response(status_code=204)


@router.get("/trips/{trip_id}", response_model=TripDetailResponse)
def get_trip_endpoint(
    trip_id: str,
    session: Session = Depends(get_session),
    current_user_id: str = Depends(get_current_user_id),
) -> TripDetailResponse:
    view: TripView = load_trip_for_user(session, current_user_id, trip_id)
    return TripDetailResponse(
        id=view.id,
        title=view.title,
        destination=view.destination,
        start_date=view.start_date,
        end_date=view.end_date,
        currency=view.currency,
        owner_member_id=view.owner_member_id,
        members_count=view.members_count,
        days_count=view.days_count,
        members=[
            TripMemberItem(member_id=item.member_id, name=item.name, role=item.role)
            for item in view.members
        ],
        days=view.days,
    )
