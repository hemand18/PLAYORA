from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Scrim
from ..schemas import ScrimCreate, ScrimOut, SUPPORTED_GAMES

router = APIRouter(prefix="/api/scrims", tags=["scrims"])

@router.get("", response_model=list[ScrimOut])
def list_scrims(game: str | None = Query(default=None), db: Session = Depends(get_db)):
    query = db.query(Scrim).filter(Scrim.is_published.is_(True))
    if game:
        if game not in SUPPORTED_GAMES:
            raise HTTPException(status_code=400, detail="Unsupported game")
        query = query.filter(Scrim.game == game)
    return query.order_by(Scrim.id.desc()).all()

@router.post("", response_model=ScrimOut, status_code=201)
def create_scrim(payload: ScrimCreate, db: Session = Depends(get_db)):
    if payload.game not in SUPPORTED_GAMES:
        raise HTTPException(status_code=400, detail="Unsupported game")
    item = Scrim(**payload.model_dump(), slots_filled=0, is_published=False)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item
