"""Домен эпика С-4 «Создание поездки и дней» (ФТ-1, ФТ-2, ФТ-32)."""

from dataclasses import dataclass
from datetime import date, timedelta
from uuid import uuid4

from sqlalchemy.orm import Session

from app.domain.errors import ConflictError, ForbiddenError, NotFoundError
from app.infra import repositories as repo
from app.infra.models import Day, Trip, TripMember, utcnow


class TripError(Exception):
    """Базовая ошибка сценария поездки."""


class TripNotFoundError(NotFoundError):
    """Поездка не найдена или пользователь не участник (ФТ-32)."""


class TripValidationError(TripError):
    """Поле поездки не прошло проверку."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


@dataclass(frozen=True)
class TripDraft:
    title: str
    destination: str
    start_date: date
    end_date: date
    currency: str


@dataclass(frozen=True)
class TripMemberView:
    member_id: str
    name: str
    role: str


@dataclass(frozen=True)
class TripUpdateDraft:
    title: str


@dataclass(frozen=True)
class CreatedTrip:
    id: str
    title: str
    destination: str
    start_date: date
    end_date: date
    currency: str
    owner_member_id: str
    members_count: int
    days_count: int


@dataclass(frozen=True)
class TripView:
    id: str
    title: str
    destination: str
    start_date: date
    end_date: date
    currency: str
    owner_member_id: str
    members: list[TripMemberView]
    days: list[date]

    @property
    def members_count(self) -> int:
        return len(self.members)

    @property
    def days_count(self) -> int:
        return len(self.days)


def enumerate_days(start_date: date, end_date: date) -> list[date]:
    """Дни поездки по диапазону включительно; обратный диапазон даёт пустой список (ФТ-2)."""
    if end_date < start_date:
        return []
    span = (end_date - start_date).days
    return [start_date + timedelta(days=offset) for offset in range(span + 1)]


def _validate(draft: TripDraft) -> None:
    if not draft.title.strip():
        raise TripValidationError("title", "Укажите название")
    if not draft.destination.strip():
        raise TripValidationError("destination", "Укажите направление")
    if draft.end_date < draft.start_date:
        raise TripValidationError("end_date", "Дата окончания должна быть позже начала")
    if len(draft.currency) != 3 or not draft.currency.isalpha() or not draft.currency.isascii():
        raise TripValidationError("currency", "Код валюты должен состоять из трёх букв")


def create_trip(session: Session, current_user_id: str, draft: TripDraft) -> CreatedTrip:
    """Создаёт поездку, назначает владельца и создаёт дни в одной транзакции (ФТ-1, ФТ-2)."""
    _validate(draft)

    trip_id = str(uuid4())
    owner_member_id = str(uuid4())
    trip = Trip(
        id=trip_id,
        title=draft.title.strip(),
        destination=draft.destination.strip(),
        start_date=draft.start_date,
        end_date=draft.end_date,
        currency=draft.currency,
        owner_id=current_user_id,
    )
    owner = TripMember(
        id=owner_member_id,
        trip_id=trip_id,
        user_id=current_user_id,
        role="owner",
    )
    days = [
        Day(id=str(uuid4()), trip_id=trip_id, date=day)
        for day in enumerate_days(draft.start_date, draft.end_date)
    ]
    repo.create_trip(session, trip, owner, days)

    return CreatedTrip(
        id=trip_id,
        title=trip.title,
        destination=trip.destination,
        start_date=trip.start_date,
        end_date=trip.end_date,
        currency=trip.currency,
        owner_member_id=owner_member_id,
        members_count=1,
        days_count=len(days),
    )


def load_trip_for_user(session: Session, current_user_id: str, trip_id: str) -> TripView:
    """Читает поездку участнику; постороннему — `404` без данных (ФТ-32)."""
    trip = repo.get_trip(session, trip_id)
    if trip is None:
        raise TripNotFoundError()

    member = repo.get_member_for_user(session, trip_id, current_user_id)
    if member is None:
        raise TripNotFoundError()

    members = [
        TripMemberView(member_id=member_id, name=name or member_id, role=role)
        for member_id, name, role in repo.get_trip_members(session, trip_id)
    ]
    owner_member_id = next(
        (item.member_id for item in members if item.role == "owner"), member.id
    )
    days = repo.get_trip_days(session, trip_id)

    return TripView(
        id=trip.id,
        title=trip.title,
        destination=trip.destination,
        start_date=trip.start_date,
        end_date=trip.end_date,
        currency=trip.currency,
        owner_member_id=owner_member_id,
        members=members,
        days=days,
    )


def update_trip(
    session: Session,
    current_user_id: str,
    trip_id: str,
    draft: TripUpdateDraft,
) -> TripView:
    """Владелец меняет название поездки; участнику запрещено (ФТ-9, ФТ-34)."""
    trip = repo.get_trip(session, trip_id)
    if trip is None:
        raise TripNotFoundError()

    member = repo.get_member_for_user(session, trip_id, current_user_id)
    if member is None:
        raise TripNotFoundError()

    if member.role != "owner":
        raise ForbiddenError()

    if not draft.title.strip():
        raise TripValidationError("title", "Укажите название")

    trip.title = draft.title.strip()
    trip.updated_at = utcnow()
    trip.version = (trip.version or 0) + 1
    repo.save_trip(session, trip)

    return load_trip_for_user(session, current_user_id, trip_id)


def leave_trip(session: Session, current_user_id: str, trip_id: str) -> None:
    """Участник выходит из поездки; владельцу и участнику в расходах нельзя (ФТ-29, ФТ-30)."""
    trip = repo.get_trip(session, trip_id)
    if trip is None:
        raise TripNotFoundError()

    member = repo.get_member_for_user(session, trip_id, current_user_id)
    if member is None:
        raise TripNotFoundError()

    if member.role == "owner":
        raise ForbiddenError()

    if repo.member_in_expenses(session, member.id):
        raise ConflictError()

    repo.delete_member(session, member)
