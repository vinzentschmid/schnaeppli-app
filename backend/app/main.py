"""SchnäppleJäger – Web-App (Bericht + Bewertung + Konfiguration)."""
import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Base, SessionLocal, engine, get_db
from .importer import export_all, export_ratings, import_inbox
from .models import Config, DEFAULT_CONFIG, Find, RatingLog
from .schemas import ConfigIn, FindIn, RatingIn, StatusIn

STATIC_DIR = Path(__file__).parent / "static"
POLL_SECONDS = int(os.getenv("INBOX_POLL_SECONDS", "60"))


def _seed_config() -> None:
    with SessionLocal() as db:
        if db.get(Config, 1) is None:
            db.add(Config(id=1, data=DEFAULT_CONFIG))
            db.commit()
        export_all(db)


async def _inbox_poller() -> None:
    """Importiert regelmäßig neue Funde aus data/inbox/."""
    while True:
        try:
            with SessionLocal() as db:
                import_inbox(db)
        except Exception as exc:  # pragma: no cover
            print(f"[inbox-poller] Fehler: {exc}")
        await asyncio.sleep(POLL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    _seed_config()
    with SessionLocal() as db:
        import_inbox(db)
    task = asyncio.create_task(_inbox_poller())
    yield
    task.cancel()


app = FastAPI(title="SchnäppleJäger", lifespan=lifespan)


def threshold(db: Session) -> int:
    cfg = db.get(Config, 1)
    if cfg and isinstance(cfg.data, dict):
        try:
            return int(cfg.data.get("rules", {}).get("rating_threshold", 7))
        except (TypeError, ValueError):
            pass
    return int(os.getenv("RATING_THRESHOLD", "7"))


# ---------- API ----------

@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/finds")
def list_finds(include_hidden: bool = False, db: Session = Depends(get_db)):
    """Standard: aktive Funde, die NICHT unter der Bewertungsschwelle liegen.

    Funde mit Bewertung < Schwelle werden automatisch ausgeblendet
    (verschwinden aus dem Bericht), bleiben aber als Lernsignal in der DB.
    """
    thr = threshold(db)
    finds = db.scalars(select(Find).order_by(Find.score.desc().nullslast())).all()
    visible, hidden = [], []
    for f in finds:
        is_hidden = (
            f.status != "active"
            or (f.user_rating is not None and f.user_rating < thr)
        )
        (hidden if is_hidden else visible).append(f.to_dict())
    if include_hidden:
        return {"threshold": thr, "visible": visible, "hidden": hidden}
    return {"threshold": thr, "visible": visible, "hidden_count": len(hidden)}


@app.post("/api/finds")
def create_find(payload: FindIn, db: Session = Depends(get_db)):
    from .importer import upsert_find
    find = upsert_find(db, payload.model_dump())
    db.commit()
    return find.to_dict()


@app.post("/api/finds/{find_id}/rating")
def rate_find(find_id: int, payload: RatingIn, db: Session = Depends(get_db)):
    if not 1 <= payload.value <= 10:
        raise HTTPException(400, "Bewertung muss zwischen 1 und 10 liegen.")
    find = db.get(Find, find_id)
    if not find:
        raise HTTPException(404, "Fund nicht gefunden.")
    find.user_rating = payload.value
    db.add(RatingLog(find_id=find.id, value=payload.value))
    db.commit()
    export_ratings(db)  # Lernsignal sofort für den Agenten exportieren
    return {"id": find.id, "user_rating": find.user_rating, "threshold": threshold(db)}


@app.post("/api/finds/{find_id}/status")
def set_status(find_id: int, payload: StatusIn, db: Session = Depends(get_db)):
    if payload.status not in ("active", "sold", "removed", "hidden"):
        raise HTTPException(400, "Ungültiger Status.")
    find = db.get(Find, find_id)
    if not find:
        raise HTTPException(404, "Fund nicht gefunden.")
    find.status = payload.status
    db.commit()
    from .importer import export_active
    export_active(db)
    return find.to_dict()


@app.get("/api/config")
def get_config(db: Session = Depends(get_db)):
    cfg = db.get(Config, 1)
    return cfg.data if cfg else DEFAULT_CONFIG


@app.put("/api/config")
def update_config(payload: ConfigIn, db: Session = Depends(get_db)):
    cfg = db.get(Config, 1)
    if cfg is None:
        cfg = Config(id=1, data=payload.data)
        db.add(cfg)
    else:
        cfg.data = payload.data
    db.commit()
    export_all(db)  # Profil sofort für den Agenten exportieren
    return cfg.data


@app.post("/api/import")
def trigger_import(db: Session = Depends(get_db)):
    n = import_inbox(db)
    return {"imported": n}


# ---------- Frontend ----------

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def index():
    return FileResponse(str(STATIC_DIR / "index.html"))
