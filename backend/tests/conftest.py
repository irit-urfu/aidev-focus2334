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
            User(id="anya", name="Аня"),
            User(id="boris", name="Борис"),
            User(id="vera", name="Вера"),
            User(id="gleb", name="Глеб"),
        ]
    )
    db.add(
        Trip(
            id="trip_kazan",
            title="Казань",
            destination="Казань",
            start_date=date(2027, 3, 12),
            end_date=date(2027, 3, 15),
            currency="RUB",
            owner_id="anya",
        )
    )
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
def seeded_expenses(db: Session, seeded: None) -> None:
    """Расходы Р-1 и Р-2 из design.md: балансы Аня +900 ₽, Борис −900 ₽."""
    from app.infra.models import Expense, ExpenseShare

    db.add_all(
        [
            Expense(
                id="exp_1",
                trip_id="trip_kazan",
                amount_minor=300000,
                payer_id="anya",
                category_code="food",
                day_id="day_12",
                author_id="anya",
            ),
            Expense(
                id="exp_2",
                trip_id="trip_kazan",
                amount_minor=120000,
                payer_id="boris",
                category_code="excursions",
                day_id="day_12",
                author_id="boris",
            ),
        ]
    )
    db.add_all(
        [
            ExpenseShare(expense_id="exp_1", member_id="anya", share_minor=150000),
            ExpenseShare(expense_id="exp_1", member_id="boris", share_minor=150000),
            ExpenseShare(expense_id="exp_2", member_id="anya", share_minor=60000),
            ExpenseShare(expense_id="exp_2", member_id="boris", share_minor=60000),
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


@pytest.fixture
def anon_client(session_factory) -> Iterator[TestClient]:
    """Клиент без подмены текущего пользователя: проверяет 401 без токена."""

    def override_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides.pop(get_current_user_id, None)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
