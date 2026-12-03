"""Release readiness probes only read dependencies; they never call paid providers."""
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.db.base import get_db
from backend.services.storage import get_storage

router = APIRouter(tags=["health"])


@router.get("/ready")
def ready(db: Session = Depends(get_db)):
    try:
        head = ScriptDirectory.from_config(Config(str(Path(__file__).resolve().parents[3] / "alembic.ini"))).get_current_head()
        current = db.scalar(text("SELECT version_num FROM alembic_version"))
        if current != head or not get_storage().is_ready():
            raise RuntimeError("DependenciesNotReady")
    except Exception:
        return JSONResponse({"status": "not_ready"}, status_code=503, headers={"Cache-Control": "no-store"})
    return JSONResponse({"status": "ready"}, headers={"Cache-Control": "no-store"})
