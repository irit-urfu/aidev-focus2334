from collections.abc import Iterator
from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user_id, get_session
from app.main import app


@pytest.fixture
def engine():
    from app.infra.models import Base

    test_engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    yield test_engine
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture
def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db(session_factory) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture
def current_user() -> dict[str, str]:
    return {"id": "anya"}


@pytest.fixture
def seeded(db: Session) -> None:
    from app.infra.models import Category, Day, Trip, TripMember, User

    db.add_all(
        [
            User(id="anya"),
            User(id="boris"),
            User(id="vera"),
            User(id="gleb"),
        ]
    )
    db.add(Trip(id="trip_kazan", start_date=date(2027, 3, 12), end_date=date(2027, 3, 15)))
    db.add_all(
        [
            TripMember(
                id="anya",
                trip_id="trip_kazan",
                user_id="anya",
                role="owner",
                joined_at=datetime(2027, 3, 1, 10, 0, tzinfo=timezone.utc),
            ),
            TripMember(
                id="boris",
                trip_id="trip_kazan",
                user_id="boris",
                role="member",
                joined_at=datetime(2027, 3, 1, 11, 0, tzinfo=timezone.utc),
            ),
            TripMember(
                id="vera",
                trip_id="trip_kazan",
                user_id="vera",
                role="member",
                joined_at=datetime(2027, 3, 1, 12, 0, tzinfo=timezone.utc),
            ),
        ]
    )
    db.add_all(
        [
            Day(id=f"day_{day}", trip_id="trip_kazan", date=date(2027, 3, day))
            for day in (12, 13, 14, 15)
        ]
    )
    db.add_all(
        [
            Category(code="food", title="Еда"),
            Category(code="lodging", title="Жильё"),
            Category(code="transport", title="Транспорт"),
            Category(code="excursions", title="Экскурсии"),
            Category(code="other", title="Прочее"),
        ]
    )
    db.commit()


@pytest.fixture
def client(session_factory, current_user) -> Iterator[TestClient]:
    def override_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_current_user_id] = lambda: current_user["id"]
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
