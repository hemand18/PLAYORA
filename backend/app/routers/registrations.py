from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ..database import get_db
from ..models import Scrim, ScrimRegistration, Team, User
from ..schemas import RegistrationCreate, RegistrationOut
from .auth import get_current_user

router = APIRouter(tags=["registrations"])

def now_iso(): return datetime.now(timezone.utc).isoformat()
def registration_view(row, scrim, team=None):
    return RegistrationOut(id=row.id, scrim_id=scrim.id, scrim_title=scrim.title, game=scrim.game,
        registration_type=row.registration_type, team_name=team.name if team else None,
        status=row.status, amount_paise=row.amount_paise, created_at=row.created_at)
def get_scrim(db, scrim_id):
    item=db.query(Scrim).filter(Scrim.id==scrim_id, Scrim.is_published.is_(True)).with_for_update().first()
    if not item: raise HTTPException(status_code=404, detail="Scrim not found or not published")
    return item

@router.post("/api/scrims/{scrim_id}/register", response_model=RegistrationOut, status_code=201)
def register_for_scrim(scrim_id: int, payload: RegistrationCreate, db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    scrim=get_scrim(db,scrim_id)
    if payload.registration_type == "solo":
        if payload.team_id is not None: raise HTTPException(status_code=422, detail="Do not send team_id for solo registration")
        if scrim.registration_type not in {"solo","both"}: raise HTTPException(status_code=400, detail="This scrim accepts team registrations only")
        team=None
    else:
        if payload.team_id is None: raise HTTPException(status_code=422, detail="Select a team for team registration")
        if scrim.registration_type not in {"team","both"}: raise HTTPException(status_code=400, detail="This scrim accepts solo registrations only")
        team=db.query(Team).filter(Team.id==payload.team_id, Team.game==scrim.game).first()
        if not team: raise HTTPException(status_code=404, detail="Matching game team not found")
        if team.captain_id != user.id: raise HTTPException(status_code=403, detail="Only the team captain can register this team")
    existing=db.query(ScrimRegistration).filter(ScrimRegistration.scrim_id==scrim.id,
        ScrimRegistration.user_id==user.id).first()
    if existing: raise HTTPException(status_code=409, detail="You already have a registration for this scrim")
    if scrim.slots_filled >= scrim.slots_total: raise HTTPException(status_code=409, detail="This scrim is full")
    amount=scrim.entry_fee_paise
    if amount > 0:
        raise HTTPException(status_code=503, detail="Paid scrim registrations are coming soon. Please join a free scrim for now.")
    row=ScrimRegistration(scrim_id=scrim.id,user_id=user.id,team_id=team.id if team else None,
        registration_type=payload.registration_type,status="pending_approval" if scrim.requires_approval else "confirmed",
        amount_paise=amount,created_at=now_iso())
    if amount == 0: scrim.slots_filled += 1
    db.add(row)
    try: db.flush()
    except IntegrityError:
        db.rollback(); raise HTTPException(status_code=409, detail="Duplicate registration")
    db.commit(); db.refresh(row)
    return registration_view(row,scrim,team)

@router.get("/api/registrations/me", response_model=list[RegistrationOut])
def my_registrations(db: Session=Depends(get_db), user: User=Depends(get_current_user)):
    rows=db.query(ScrimRegistration,Scrim,Team).join(Scrim,Scrim.id==ScrimRegistration.scrim_id).outerjoin(
        Team,Team.id==ScrimRegistration.team_id).filter(ScrimRegistration.user_id==user.id).order_by(
        ScrimRegistration.id.desc()).all()
    return [registration_view(reg,scrim,team) for reg,scrim,team in rows]

