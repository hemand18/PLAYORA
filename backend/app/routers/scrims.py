from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Scrim, User
from ..schemas import ScrimCreate, ScrimOut, SUPPORTED_GAMES
from .auth import get_current_user

router = APIRouter(prefix="/api/scrims", tags=["scrims"])

def require_organizer(user: User):
    if user.role not in {"organizer", "admin"}:
        raise HTTPException(status_code=403, detail="Organizer or admin access required")

@router.get("", response_model=list[ScrimOut])
def list_scrims(game: str | None = Query(default=None), db: Session = Depends(get_db)):
    query = db.query(Scrim).filter(Scrim.is_published.is_(True))
    if game:
        if game not in SUPPORTED_GAMES:
            raise HTTPException(status_code=400, detail="Unsupported game")
        query = query.filter(Scrim.game == game)
    return query.order_by(Scrim.id.desc()).all()

@router.get("/manage", response_model=list[ScrimOut])
def organizer_scrims(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_organizer(user)
    query = db.query(Scrim)
    if user.role != "admin": query = query.filter(Scrim.organizer_id == user.id)
    return query.order_by(Scrim.id.desc()).all()

@router.get("/{scrim_id}", response_model=ScrimOut)
def get_scrim(scrim_id: int, db: Session = Depends(get_db)):
    item = db.query(Scrim).filter(Scrim.id == scrim_id, Scrim.is_published.is_(True)).first()
    if not item: raise HTTPException(status_code=404, detail="Scrim not found")
    return item

@router.post("", response_model=ScrimOut, status_code=201)
def create_scrim(payload: ScrimCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_organizer(user)
    item = Scrim(**payload.model_dump(), slots_filled=0, is_published=False, organizer_id=user.id)
    db.add(item); db.commit(); db.refresh(item)
    return item

@router.patch("/{scrim_id}/publish", response_model=ScrimOut)
def publish_scrim(scrim_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_organizer(user)
    item = db.query(Scrim).filter(Scrim.id == scrim_id).first()
    if not item: raise HTTPException(status_code=404, detail="Scrim not found")
    if user.role != "admin" and item.organizer_id != user.id: raise HTTPException(status_code=403, detail="You do not own this scrim")
    item.is_published = True; db.commit(); db.refresh(item)
    return item

@router.delete("/{scrim_id}", status_code=204)
def delete_scrim(scrim_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_organizer(user)
    item = db.query(Scrim).filter(Scrim.id == scrim_id).first()
    if not item: raise HTTPException(status_code=404, detail="Scrim not found")
    if user.role != "admin" and item.organizer_id != user.id: raise HTTPException(status_code=403, detail="You do not own this scrim")
    if item.slots_filled: raise HTTPException(status_code=409, detail="Cannot delete a scrim that already has confirmed registrations")
    db.delete(item); db.commit()
