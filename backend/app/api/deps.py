from collections.abc import Iterator

from fastapi import Header
from sqlalchemy.orm import Session

from app.infra.db import SessionLocal


class UnauthorizedError(Exception):
    """Нет или не разобран токен. OQ-1: способ входа не реализуется."""


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


def get_current_user_id(authorization: str | None = Header(default=None)) -> str:
    """Заглушка OQ-1: в ДЗ 7 токен не проверяется, в тестах зависимость подменяется."""
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedError()
    user_id = authorization.removeprefix("Bearer ").strip()
    if not user_id:
        raise UnauthorizedError()
    return user_id
