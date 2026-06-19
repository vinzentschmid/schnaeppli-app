"""Datei-basierte Brücke zwischen Agent und App.

Warum dateibasiert? Der SchnäppleJäger-Agent läuft in der Claude-Umgebung und hat
Dateizugriff auf den Projektordner, aber nicht zwingend Netzwerkzugriff auf den
Docker-Container. Deshalb tauschen Agent und App über den gemeinsamen `data/`-Ordner:

  data/inbox/*.json     -> neue Funde, die der Agent ablegt (App importiert sie)
  data/exports/profile.json -> aktuelle Konfiguration (Agent liest Geschmack + Ort)
  data/exports/ratings.json -> alle Nutzerbewertungen (Agent lernt daraus)

Zusätzlich gibt es die REST-Endpunkte (/api/finds POST, /api/import), falls der
Agent doch direkt über HTTP erreichen kann.
"""
import hashlib
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Config, Find, RatingLog

DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
INBOX_DIR = DATA_DIR / "inbox"
PROCESSED_DIR = INBOX_DIR / "processed"
EXPORT_DIR = DATA_DIR / "exports"


def _ensure_dirs() -> None:
    for d in (INBOX_DIR, PROCESSED_DIR, EXPORT_DIR):
        d.mkdir(parents=True, exist_ok=True)


def derive_external_id(item: dict) -> str:
    """Stabile ID aus external_id, sonst aus dem Link (letztes Zahlensegment)."""
    if item.get("external_id"):
        return str(item["external_id"])
    link = item.get("link", "")
    m = re.search(r"(\d{6,})", link)
    if m:
        return m.group(1)
    return hashlib.sha1(link.encode("utf-8")).hexdigest()[:16]


def upsert_find(db: Session, item: dict) -> Find:
    ext = derive_external_id(item)
    find = db.scalar(select(Find).where(Find.external_id == ext))
    if find is None:
        find = Find(external_id=ext, link=item.get("link", ""))
        db.add(find)
    # Felder aktualisieren (nur gesetzte überschreiben)
    for field in (
        "title", "price", "market_price", "savings_pct", "location",
        "designer", "style_fit", "score", "reason", "image_url", "source", "link",
    ):
        if item.get(field) is not None:
            setattr(find, field, item[field])
    # Status darf vom Agenten gesetzt werden (z.B. {"link":..., "status":"sold"}),
    # damit verkaufte Inserate über die Inbox als tot markiert werden können.
    if item.get("status"):
        find.status = item["status"]
    elif find.status in (None, ""):
        find.status = "active"
    return find


def import_inbox(db: Session) -> int:
    """Liest alle JSON-Dateien aus data/inbox/ und importiert die Funde.

    Jede Datei darf ein einzelnes Fund-Objekt oder eine Liste von Funden sein.
    Verarbeitete Dateien wandern nach data/inbox/processed/.
    """
    _ensure_dirs()
    count = 0
    for path in sorted(INBOX_DIR.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        items = payload if isinstance(payload, list) else [payload]
        for item in items:
            if not item.get("link"):
                continue
            upsert_find(db, item)
            count += 1
        db.commit()
        # Datei archivieren
        dest = PROCESSED_DIR / f"{datetime.utcnow():%Y%m%dT%H%M%S}_{path.name}"
        shutil.move(str(path), str(dest))
    if count:
        export_all(db)
    return count


def export_profile(db: Session) -> None:
    """Schreibt die aktuelle Konfiguration als profile.json für den Agenten."""
    _ensure_dirs()
    cfg = db.get(Config, 1)
    if cfg:
        (EXPORT_DIR / "profile.json").write_text(
            json.dumps(cfg.data, ensure_ascii=False, indent=2), encoding="utf-8"
        )


def export_ratings(db: Session) -> None:
    """Schreibt alle bewerteten Funde als ratings.json (Lernsignal für den Agenten)."""
    _ensure_dirs()
    rows = db.scalars(select(Find).where(Find.user_rating.isnot(None))).all()
    threshold = _threshold(db)
    out = [
        {
            "title": f.title,
            "designer": f.designer,
            "link": f.link,
            "rating": f.user_rating,
            "verdict": "gefällt" if f.user_rating >= threshold else "gefällt nicht",
            "price": f.price,
            "location": f.location,
        }
        for f in rows
    ]
    (EXPORT_DIR / "ratings.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def export_active(db: Session) -> None:
    """Schreibt die aktuell aktiven Funde als active_finds.json.

    Der Agent liest diese Liste, prüft die Links auf Verfügbarkeit und kann
    verkaufte Inserate über eine Inbox-Datei ({"link":..., "status":"sold"})
    wieder als tot markieren – Aufräumen im selben Lauf wie die Suche.
    """
    _ensure_dirs()
    rows = db.scalars(select(Find).where(Find.status == "active")).all()
    out = [
        {"external_id": f.external_id, "title": f.title, "link": f.link,
         "price": f.price, "location": f.location}
        for f in rows
    ]
    (EXPORT_DIR / "active_finds.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def export_all(db: Session) -> None:
    export_profile(db)
    export_ratings(db)
    export_active(db)


def _threshold(db: Session) -> int:
    cfg = db.get(Config, 1)
    if cfg and isinstance(cfg.data, dict):
        try:
            return int(cfg.data.get("rules", {}).get("rating_threshold", 7))
        except (TypeError, ValueError):
            pass
    return int(os.getenv("RATING_THRESHOLD", "7"))
