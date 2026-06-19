"""Datenbank-Setup (SQLAlchemy).

Standard ist Postgres (in Docker). Fällt auf eine lokale SQLite-Datei zurück,
wenn keine DATABASE_URL gesetzt ist – praktisch für schnelle Tests ohne Docker.
"""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./data/schnaeppli.db",  # Fallback für lokalen Test ohne Docker
)

# SQLite braucht ein spezielles Flag für Multithreading (uvicorn).
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, echo=False, future=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
