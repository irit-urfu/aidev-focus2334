import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Целевая СУБД — PostgreSQL 16 (architecture.md §2). В ДЗ 7 деплой не входит,
# поэтому по умолчанию локально используется SQLite; стенд задаёт DATABASE_URL.
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite+pysqlite:///./poezdka.db")

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
