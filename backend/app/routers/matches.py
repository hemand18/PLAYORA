from datetime import datetime, timezone
from pathlib import Path
import base64, hashlib, json
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from ..database import get_db, settings
from ..models import Match, MatchResult, Notification, Payment, Scrim, ScrimRegistration, Team, TeamMembership, User
from .auth import get_current_user
from ..realtime import hub
from ..models import ChatRoom

router = APIRouter(tags=["matches, organizer and leaderboard"])
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
_key = base64.urlsafe_b64encode(hashlib.sha256(settings.jwt_secret.encode()).digest())
_cipher = Fernet(_key)

def now_iso(): return datetime.now(timezone.utc).isoformat()
def protect(value): return _cipher.encrypt(value.encode()).decode() if value else None
def reveal(value):
    if not value: return ""
    try: return _cipher.decrypt(value.encode()).decode()
    except InvalidToken: raise HTTPException(status_code=500, detail="Lobby credentials cannot be decrypted; check JWT_SECRET consistency")
def organizer_check(user, scrim):
    if user.role not in {"organizer", "admin"}: raise HTTPException(status_code=403, detail="Organizer access required")
    if user.role != "admin" and scrim.organizer_id != user.id: raise HTTPException(status_code=403, detail="You do not own this scrim")
def notify(db, user_id, title, message, category="match", link=None):
    db.add(Notification(user_id=user_id,title=title,message=message,category=category,link=link,is_read=False,created_at=now_iso()))
def notify_scrim_participants(db, scrim_id, title, message, category="match", link=None):
    regs=db.query(ScrimRegistration).filter(ScrimRegistration.scrim_id==scrim_id,ScrimRegistration.status=="confirmed").all()
    user_ids={r.user_id for r in regs}
    for reg in regs:
        if reg.team_id:
            user_ids.update(m.user_id for m in db.query(TeamMembership).filter(TeamMembership.team_id==reg.team_id).all())
    for uid in user_ids: notify(db,uid,title,message,category,link)
def match_out(m):
    return {"id":m.id,"scrim_id":m.scrim_id,"title":m.title,"round_name":m.round_name,"scheduled_at":m.scheduled_at,"status":m.status,"lobby_visible":m.lobby_visible,"created_at":m.created_at,"tournament_id":m.tournament_id,"bracket_round":m.bracket_round,"bracket_position":m.bracket_position,"participant_a_registration_id":m.participant_a_registration_id,"participant_b_registration_id":m.participant_b_registration_id,"winner_registration_id":m.winner_registration_id}
async def publish_match_event(db, match, event_type, message):
    payload={"type":"match_update","event":event_type,"match_id":match.id,"title":match.title,"status":match.status,"message":message,"updated_at":match.updated_at}
    await hub.publish(f"match:{match.id}",payload)
    room=db.query(ChatRoom).filter(ChatRoom.room_type=="match",ChatRoom.scope_key==str(match.id)).first()
    if room: await hub.publish(f"room:{room.id}",payload)
    regs=db.query(ScrimRegistration).filter(ScrimRegistration.scrim_id==match.scrim_id,ScrimRegistration.status=="confirmed").all()
    recipients={r.user_id for r in regs}
    for reg in regs:
        if reg.team_id: recipients.update(x.user_id for x in db.query(TeamMembership).filter(TeamMembership.team_id==reg.team_id).all())
    for uid in recipients:
        await hub.publish(f"user:{uid}",payload)

def participant_registration_ids(db, user, scrim_id):
    regs=db.query(ScrimRegistration).filter(ScrimRegistration.scrim_id==scrim_id,ScrimRegistration.status=="confirmed").all()
    allowed=[]
    for reg in regs:
        if reg.user_id==user.id: allowed.append(reg.id); continue
        if reg.team_id and db.query(TeamMembership).filter(TeamMembership.team_id==reg.team_id,TeamMembership.user_id==user.id).first(): allowed.append(reg.id)
    return allowed

@router.post("/api/organizer/scrims/{scrim_id}/matches", status_code=201)
async def create_match(scrim_id:int, payload:dict, db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    scrim=db.query(Scrim).filter(Scrim.id==scrim_id).first()
    if not scrim: raise HTTPException(404,"Scrim not found")
    organizer_check(user,scrim)
    title=str(payload.get("title", "")).strip(); scheduled=str(payload.get("scheduled_at", "")).strip()
    if len(title)<3 or len(title)>120 or len(scheduled)<8: raise HTTPException(422,"Enter a match title and scheduled date/time")
    m=Match(scrim_id=scrim.id,title=title,round_name=str(payload.get("round_name") or "Round 1")[:80],scheduled_at=scheduled,status="upcoming",created_at=now_iso(),updated_at=now_iso())
    db.add(m); db.flush()
    notify_scrim_participants(db,scrim.id,"Match scheduled",f"{title} is scheduled for {scheduled}.",link=f"/matches/{m.id}")
    db.commit(); db.refresh(m); await publish_match_event(db,m,"scheduled",f"{m.title} has been scheduled."); return match_out(m)

@router.get("/api/organizer/scrims/{scrim_id}/matches")
def organizer_matches(scrim_id:int, db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    scrim=db.query(Scrim).filter(Scrim.id==scrim_id).first()
    if not scrim: raise HTTPException(404,"Scrim not found")
    organizer_check(user,scrim)
    return [match_out(m) for m in db.query(Match).filter(Match.scrim_id==scrim_id).order_by(Match.id.desc()).all()]

@router.patch("/api/organizer/matches/{match_id}")
async def update_match(match_id:int, payload:dict, db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    m=db.query(Match).filter(Match.id==match_id).first()
    if not m: raise HTTPException(404,"Match not found")
    scrim=db.query(Scrim).filter(Scrim.id==m.scrim_id).first(); organizer_check(user,scrim)
    if "status" in payload:
        status=payload["status"]
        if status not in {"upcoming","live","completed","cancelled"}: raise HTTPException(422,"Invalid match status")
        m.status=status
        notify_scrim_participants(db,scrim.id,"Match status updated",f"{m.title} is now {status.upper()}.",link=f"/matches/{m.id}")
    if "scheduled_at" in payload: m.scheduled_at=str(payload["scheduled_at"])
    if "room_id" in payload: m.room_id_encrypted=protect(str(payload["room_id"]).strip())
    if "room_password" in payload: m.room_password_encrypted=protect(str(payload["room_password"]).strip())
    if "lobby_visible" in payload: m.lobby_visible=bool(payload["lobby_visible"])
    m.updated_at=now_iso(); db.commit(); db.refresh(m); await publish_match_event(db,m,"updated","Match details or status changed."); return match_out(m)

@router.get("/api/matches/me")
def my_matches(db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    regs=db.query(ScrimRegistration).filter(ScrimRegistration.status=="confirmed").all()
    scrim_ids=set()
    for reg in regs:
        if reg.user_id==user.id or (reg.team_id and db.query(TeamMembership).filter(TeamMembership.team_id==reg.team_id,TeamMembership.user_id==user.id).first()): scrim_ids.add(reg.scrim_id)
    rows=db.query(Match,Scrim).join(Scrim,Scrim.id==Match.scrim_id).filter(Match.scrim_id.in_(scrim_ids)).order_by(Match.scheduled_at.asc()).all() if scrim_ids else []
    return [{**match_out(m),"scrim_title":s.title,"game":s.game} for m,s in rows]

@router.get("/api/matches/{match_id}/lobby")
def get_lobby(match_id:int, db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    m=db.query(Match).filter(Match.id==match_id).first()
    if not m: raise HTTPException(404,"Match not found")
    if not m.lobby_visible: raise HTTPException(403,"Lobby credentials have not been released")
    allowed=participant_registration_ids(db,user,m.scrim_id)
    if not allowed: raise HTTPException(403,"Only confirmed scrim participants can view lobby credentials")
    return {"match_id":m.id,"room_id":reveal(m.room_id_encrypted),"room_password":reveal(m.room_password_encrypted),"status":m.status}

@router.post("/api/organizer/registrations/{registration_id}/decision")
def registration_decision(registration_id:int,payload:dict,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    reg=db.query(ScrimRegistration).filter(ScrimRegistration.id==registration_id).first()
    if not reg: raise HTTPException(404,"Registration not found")
    scrim=db.query(Scrim).filter(Scrim.id==reg.scrim_id).first(); organizer_check(user,scrim)
    action=payload.get("action")
    if action not in {"approve","reject"}: raise HTTPException(422,"Action must be approve or reject")
    if reg.status=="pending_payment": raise HTTPException(409,"Payment must be completed before approval")
    if action=="approve":
        if reg.status in {"rejected","cancelled"}: raise HTTPException(409,"Rejected registration cannot be approved")
        if reg.status=="payment_review":
            if scrim.slots_filled >= scrim.slots_total: raise HTTPException(409,"No slot is available to approve this paid registration")
            scrim.slots_filled += 1
            payment=db.query(Payment).filter(Payment.registration_id==reg.id).first()
            if payment: payment.status="paid"
        reg.status="confirmed"
    else:
        if reg.status in {"confirmed","pending_approval"}: scrim.slots_filled=max(0,scrim.slots_filled-1)
        payment=db.query(Payment).filter(Payment.registration_id==reg.id).first()
        if payment and payment.status in {"paid","review"}: payment.status="refund_required"
        reg.status="rejected"
    notify(db,reg.user_id,"Registration update",f"Your registration for {scrim.title} was {action}d.","registration")
    if reg.team_id:
        for member in db.query(TeamMembership).filter(TeamMembership.team_id==reg.team_id).all():
            if member.user_id != reg.user_id: notify(db,member.user_id,"Team registration update",f"Your team registration for {scrim.title} was {action}d.","registration")
    db.commit(); return {"status":reg.status}

@router.post("/api/organizer/matches/{match_id}/results")
async def submit_results(match_id:int, results_json:str=Form(...), screenshot:UploadFile|None=File(default=None), db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    m=db.query(Match).filter(Match.id==match_id).first()
    if not m: raise HTTPException(404,"Match not found")
    scrim=db.query(Scrim).filter(Scrim.id==m.scrim_id).first(); organizer_check(user,scrim)
    try: items=json.loads(results_json)
    except Exception: raise HTTPException(422,"results_json must be valid JSON")
    if not isinstance(items,list) or not items: raise HTTPException(422,"Add at least one result")
    proof_url=None
    if screenshot:
        if screenshot.content_type not in {"image/png","image/jpeg","image/webp"}: raise HTTPException(415,"Proof must be PNG, JPEG or WebP")
        data=await screenshot.read()
        if len(data)>5*1024*1024: raise HTTPException(413,"Screenshot must be 5 MB or smaller")
        ext={"image/png":".png","image/jpeg":".jpg","image/webp":".webp"}[screenshot.content_type]
        filename=f"match-{m.id}-{int(datetime.now().timestamp())}{ext}"
        (UPLOAD_DIR/filename).write_bytes(data); proof_url=f"/api/matches/proofs/{filename}"
    winner_seen=False
    for item in items:
        try:
            rid=int(item["registration_id"]); placement=int(item.get("placement",0)); kills=int(item.get("kills",0)); points=int(item.get("points",0))
        except Exception: raise HTTPException(422,"Each result needs registration_id and numeric placement, kills and points")
        reg=db.query(ScrimRegistration).filter(ScrimRegistration.id==rid,ScrimRegistration.scrim_id==scrim.id,ScrimRegistration.status=="confirmed").first()
        if not reg: raise HTTPException(400,f"Registration {rid} is not a confirmed participant")
        if m.tournament_id and rid not in {m.participant_a_registration_id,m.participant_b_registration_id}: raise HTTPException(400,f"Registration {rid} is not assigned to this bracket match")
        is_winner=bool(item.get("is_winner",False))
        if is_winner and winner_seen: raise HTTPException(422,"Only one winner can be selected per match")
        winner_seen=winner_seen or is_winner
        row=db.query(MatchResult).filter(MatchResult.match_id==m.id,MatchResult.registration_id==rid).first()
        if not row:
            row=MatchResult(match_id=m.id,registration_id=rid,submitted_by=user.id,created_at=now_iso()); db.add(row)
        row.placement=max(0,placement); row.kills=max(0,kills); row.points=max(0,points); row.is_winner=is_winner; row.proof_url=proof_url or row.proof_url; row.notes=str(item.get("notes", ""))[:500]
        notify(db,reg.user_id,"Match results posted",f"Results for {m.title} are available.","result",f"/matches/{m.id}")
        if reg.team_id:
            for member in db.query(TeamMembership).filter(TeamMembership.team_id==reg.team_id).all():
                if member.user_id != reg.user_id: notify(db,member.user_id,"Match results posted",f"Results for {m.title} are available.","result",f"/matches/{m.id}")
    if not winner_seen: raise HTTPException(422,"Mark one winning participant before publishing results")
    m.status="completed"; m.updated_at=now_iso(); db.commit(); await publish_match_event(db,m,"results_published","Official match results have been published.")
    return {"status":"published","match_id":m.id,"proof_url":proof_url,"results_count":len(items)}

@router.get("/api/matches/{match_id}/results")
def match_results(match_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    m=db.query(Match).filter(Match.id==match_id).first()
    if not m: raise HTTPException(404,"Match not found")
    regs=db.query(ScrimRegistration).filter(ScrimRegistration.scrim_id==m.scrim_id,ScrimRegistration.status=="confirmed").all()
    allowed=any(r.user_id==user.id or (r.team_id and db.query(TeamMembership).filter(TeamMembership.team_id==r.team_id,TeamMembership.user_id==user.id).first()) for r in regs)
    if user.role in {"organizer","admin"}:
        scrim=db.query(Scrim).filter(Scrim.id==m.scrim_id).first()
        organizer_check(user,scrim)
    elif not allowed: raise HTTPException(403,"Participant access required")
    rows=db.query(MatchResult,ScrimRegistration,User,Team).join(ScrimRegistration,ScrimRegistration.id==MatchResult.registration_id).join(User,User.id==ScrimRegistration.user_id).outerjoin(Team,Team.id==ScrimRegistration.team_id).filter(MatchResult.match_id==m.id).order_by(MatchResult.placement.asc()).all()
    return [{"id":r.id,"registration_id":reg.id,"participant":team.name if team else u.full_name,"team_id":reg.team_id,"placement":r.placement,"kills":r.kills,"points":r.points,"is_winner":r.is_winner,"proof_url":r.proof_url,"notes":r.notes} for r,reg,u in rows]

@router.get("/api/leaderboard")
def leaderboard(limit:int=50,db:Session=Depends(get_db)):
    rows=db.query(User.id,User.full_name,func.sum(MatchResult.points).label("points"),func.sum(MatchResult.kills).label("kills"),func.count(MatchResult.id).label("matches"),func.sum(case((MatchResult.is_winner.is_(True), 1), else_=0)).label("wins")).join(ScrimRegistration,ScrimRegistration.user_id==User.id).join(MatchResult,MatchResult.registration_id==ScrimRegistration.id).group_by(User.id,User.full_name).order_by(func.sum(MatchResult.points).desc()).limit(max(1,min(limit,100))).all()
    return [{"rank":i+1,"user_id":r.id,"player":r.full_name,"points":int(r.points or 0),"kills":int(r.kills or 0),"matches":int(r.matches or 0),"wins":int(r.wins or 0)} for i,r in enumerate(rows)]

@router.get("/api/notifications/me")
def my_notifications(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    rows=db.query(Notification).filter(Notification.user_id==user.id).order_by(Notification.id.desc()).limit(100).all()
    return [{"id":n.id,"title":n.title,"message":n.message,"category":n.category,"link":n.link,"is_read":n.is_read,"created_at":n.created_at} for n in rows]

@router.patch("/api/notifications/{notification_id}/read")
def read_notification(notification_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    n=db.query(Notification).filter(Notification.id==notification_id,Notification.user_id==user.id).first()
    if not n: raise HTTPException(404,"Notification not found")
    n.is_read=True; db.commit(); return {"status":"read"}


@router.get("/api/matches/proofs/{filename}")
def get_result_proof(filename:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if "/" in filename or "\\" in filename or filename.startswith("."): raise HTTPException(400,"Invalid proof filename")
    result=db.query(MatchResult).filter(MatchResult.proof_url==f"/api/matches/proofs/{filename}").first()
    if not result: raise HTTPException(404,"Proof not found")
    match=db.query(Match).filter(Match.id==result.match_id).first()
    scrim=db.query(Scrim).filter(Scrim.id==match.scrim_id).first()
    if user.role in {"organizer","admin"}: organizer_check(user,scrim)
    else:
        allowed=participant_registration_ids(db,user,scrim.id)
        if not allowed: raise HTTPException(403,"Confirmed participant access required")
    path=UPLOAD_DIR/filename
    if not path.is_file(): raise HTTPException(404,"Proof file is unavailable")
    media={".png":"image/png",".jpg":"image/jpeg",".webp":"image/webp"}.get(path.suffix,"application/octet-stream")
    return FileResponse(path,media_type=media,filename=filename)
