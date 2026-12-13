"""Домен среза С-6 «Приглашения и участники» (ФТ-3—ФТ-8, ФТ-30)."""

import hashlib
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.domain.errors import (
    ConflictError,
    ForbiddenError,
    LimitExceededError,
    NotFoundError,
    RateLimitedError,
)
from app.infra import repositories as repo
from app.infra.models import Invitation, TripMember, utcnow

TOKEN_BYTES = 32  # token_urlsafe(32) ≈ 43 символа, энтропия ≥ 128 бит (НФТ-10)
TOKEN_TTL_DAYS = 7  # БП-8
MAX_MEMBERS = 8  # ФТ-6, НФТ-12
RATE_LIMIT_MAX = 10  # НФТ-11
RATE_LIMIT_WINDOW_SECONDS = 60

_attempts: dict[str, list[float]] = {}


@dataclass(frozen=True)
class IssuedInvitation:
    token: str
    expires_at: datetime


@dataclass(frozen=True)
class AcceptedInvitation:
    trip_id: str
    member_id: str
    role: str


def generate_token() -> str:
    """Криптографически стойкий токен приглашения (НФТ-10)."""
    return secrets.token_urlsafe(TOKEN_BYTES)


def hash_token(token: str) -> str:
    """Хеш токена для хранения; в БД открытый токен не пишется (НФТ-10)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def reset_rate_limits() -> None:
    """Очищает счётчики rate limit (для тестов и повторных прогонов)."""
    _attempts.clear()


def check_rate_limit(key: str) -> None:
    """Скользящее окно: не более RATE_LIMIT_MAX попыток за окно (НФТ-11)."""
    now = time.monotonic()
    window_start = now - RATE_LIMIT_WINDOW_SECONDS
    timestamps = [stamp for stamp in _attempts.get(key, []) if stamp >= window_start]
    if len(timestamps) >= RATE_LIMIT_MAX:
        _attempts[key] = timestamps
        raise RateLimitedError()
    timestamps.append(now)
    _attempts[key] = timestamps


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _require_owner(session: Session, current_user_id: str, trip_id: str) -> None:
    if repo.get_trip(session, trip_id) is None:
        raise NotFoundError()
    member = repo.get_member_for_user(session, trip_id, current_user_id)
    if member is None:
        raise NotFoundError()
    if member.role != "owner":
        raise ForbiddenError()


def issue_invitation(
    session: Session, current_user_id: str, trip_id: str
) -> IssuedInvitation:
    """Выдаёт одну активную ссылку, отзывая предыдущую (ФТ-3, БП-8)."""
    _require_owner(session, current_user_id, trip_id)

    now = utcnow()
    repo.revoke_active_invitations(session, trip_id, now)

    token = generate_token()
    invitation = Invitation(
        id=str(uuid4()),
        trip_id=trip_id,
        token_hash=hash_token(token),
        status="active",
        created_at=now,
        expires_at=now + timedelta(days=TOKEN_TTL_DAYS),
    )
    repo.save_invitation(session, invitation)
    return IssuedInvitation(token=token, expires_at=invitation.expires_at)


def revoke_invitation(session: Session, current_user_id: str, trip_id: str) -> None:
    """Отзывает активную ссылку; нет активной — конфликт (ФТ-4)."""
    _require_owner(session, current_user_id, trip_id)
    if not repo.revoke_active_invitations(session, trip_id, utcnow()):
        raise ConflictError()


def accept_invitation(
    session: Session, current_user_id: str, token: str
) -> AcceptedInvitation:
    """Принимает действующую ссылку идемпотентно (ФТ-5—ФТ-8)."""
    invitation = repo.get_invitation_by_hash(session, hash_token(token))
    if invitation is None:
        raise NotFoundError()
    if invitation.status != "active":
        raise NotFoundError()
    if _as_utc(invitation.expires_at) <= utcnow():
        raise NotFoundError()

    trip_id = invitation.trip_id
    existing = repo.get_member_for_user(session, trip_id, current_user_id)
    if existing is not None:
        return AcceptedInvitation(
            trip_id=trip_id, member_id=existing.id, role=existing.role
        )

    if repo.count_members(session, trip_id) >= MAX_MEMBERS:
        raise LimitExceededError()

    member = TripMember(
        id=str(uuid4()), trip_id=trip_id, user_id=current_user_id, role="member"
    )
    repo.add_member(session, member)
    return AcceptedInvitation(trip_id=trip_id, member_id=member.id, role=member.role)
