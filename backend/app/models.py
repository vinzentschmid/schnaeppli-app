"""Datenbank-Modelle: Funde, Bewertungen, Konfiguration."""
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Find(Base):
    """Ein gefundenes Inserat (vom SchnäppleJäger-Agent gemeldet)."""
    __tablename__ = "finds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Eindeutige Kennung aus dem Link, damit derselbe Fund nicht doppelt landet.
    external_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)

    title: Mapped[str] = mapped_column(String(500))
    price: Mapped[str | None] = mapped_column(String(100), nullable=True)
    market_price: Mapped[str | None] = mapped_column(String(100), nullable=True)
    savings_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    designer: Mapped[str | None] = mapped_column(String(255), nullable=True)
    style_fit: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-5
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)      # 0-100
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    link: Mapped[str] = mapped_column(String(1000))
    image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source: Mapped[str | None] = mapped_column(String(50), nullable=True)  # willhaben/shpock/...

    # active | sold | removed | hidden
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    # Nutzerbewertung 1-10 (None = noch nicht bewertet)
    user_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    ratings: Mapped[list["RatingLog"]] = relationship(
        back_populates="find", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "external_id": self.external_id,
            "title": self.title,
            "price": self.price,
            "market_price": self.market_price,
            "savings_pct": self.savings_pct,
            "location": self.location,
            "designer": self.designer,
            "style_fit": self.style_fit,
            "score": self.score,
            "reason": self.reason,
            "link": self.link,
            "image_url": self.image_url,
            "source": self.source,
            "status": self.status,
            "user_rating": self.user_rating,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RatingLog(Base):
    """Historie aller Bewertungen – Lernsignal fürs Geschmacksprofil."""
    __tablename__ = "rating_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    find_id: Mapped[int] = mapped_column(ForeignKey("finds.id"))
    value: Mapped[int] = mapped_column(Integer)  # 1-10
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    find: Mapped["Find"] = relationship(back_populates="ratings")


class Config(Base):
    """Einzige Konfigurationszeile (id=1): Ort + Geschmack des Nutzers."""
    __tablename__ = "config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    data: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


DEFAULT_CONFIG = {
    "profile_name": "Mein Profil",
    "location": {
        "country": "Österreich",
        "region": "Vorarlberg",
        "city": "",
        "postal_code": "",
        "radius_km": 100,
    },
    "taste": {
        "styles": ["Midcentury", "Bauhaus", "Japandi", "Landhaus/Blockhaus"],
        "materials": ["Teak", "Eiche hell", "Leder (Cognac/Braun)", "Chrom/Stahlrohr"],
        "colors": ["Braun", "Royal Blue", "Petrol", "Senfgelb", "Rostrot"],
        "favorite_designers": [
            "Vitra", "Eames", "USM Haller", "Thonet", "de Sede",
            "Knoll", "Cassina", "Team 7", "Voglauer",
        ],
        "avoid": ["Hochglanz-Weiß", "Pressspan", "Eiche-Rustikal"],
    },
    "rules": {
        "min_savings_pct": 60,
        "max_price": None,
        "rating_threshold": 7,
    },
}
