from datetime import datetime, timedelta, timezone
from math import ceil, log2
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from ..database import get_db
from ..models import Tournament, TournamentEntry, TournamentPrize, Match, Scrim, ScrimRegistration, Team, TeamMembership, User, MatchResult, Notification
from .auth import get_current_user
from .matches import publish_match_event

router = APIRouter(tags=["tournaments, brackets, prizes and analytics"])
def now(): return datetime.now(timezone.utc).isoformat()
def organizer_check(user, scrim):
    if user.role not in {"organizer", "admin"}: raise HTTPException(403, "Organizer access required")
    if user.role != "admin" and scrim.organizer_id != user.id: raise HTTPException(403, "You do not own this scrim")
def tournament_out(t, scrim):
    return {"id":t.id,"scrim_id":t.scrim_id,"name":t.name,"format":t.format,"status":t.status,"starts_at":t.starts_at,"interval_minutes":t.interval_minutes,"scrim_title":scrim.title,"game":scrim.game}
def notify(db, uid, title, message, link=None):
    db.add(Notification(user_id=uid,title=title,message=message,category="tournament",link=link,is_read=False,created_at=now()))
def participant_ids(db, reg):
    ids={reg.user_id}
    if reg.team_id: ids.update(x.user_id for x in db.query(TeamMembership).filter(TeamMembership.team_id==reg.team_id).all())
    return ids

@router.post("/api/organizer/scrims/{scrim_id}/tournament", status_code=201)
def create_tournament(scrim_id:int, payload:dict, db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    scrim=db.query(Scrim).filter(Scrim.id==scrim_id).first()
    if not scrim: raise HTTPException(404,"Scrim not found")
    organizer_check(user,scrim)
    if db.query(Tournament).filter(Tournament.scrim_id==scrim_id).first(): raise HTTPException(409,"A tournament already exists for this scrim")
    start=str(payload.get("starts_at") or scrim.starts_at)
    try: datetime.fromisoformat(start.replace("Z","+00:00"))
    except ValueError: raise HTTPException(422,"starts_at must be an ISO date/time")
    interval=max(10,min(int(payload.get("interval_minutes",30)),240))
    t=Tournament(scrim_id=scrim_id,name=str(payload.get("name") or scrim.title)[:120],format="single_elimination",status="draft",starts_at=start,interval_minutes=interval,created_at=now())
    db.add(t); db.flush()
    for place,label,amount in [(1,"Champion",payload.get("first_prize_paise",0)),(2,"Runner-up",payload.get("second_prize_paise",0)),(3,"Third place",payload.get("third_prize_paise",0))]:
        db.add(TournamentPrize(tournament_id=t.id,place=place,label=label,amount_paise=max(0,min(int(amount or 0),100000000)),payout_status="unassigned",updated_at=now()))
    db.commit(); db.refresh(t); return tournament_out(t,scrim)

@router.get("/api/organizer/scrims/{scrim_id}/tournament")
def get_tournament(scrim_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    scrim=db.query(Scrim).filter(Scrim.id==scrim_id).first()
    if not scrim: raise HTTPException(404,"Scrim not found")
    organizer_check(user,scrim)
    t=db.query(Tournament).filter(Tournament.scrim_id==scrim_id).first()
    if not t: return None
    return {**tournament_out(t,scrim),"prizes":prize_rows(db,t.id),"bracket":bracket_rows(db,t.id),"entries":entry_rows(db,t.id)}

def prize_rows(db, tid):
    return [{"id":p.id,"place":p.place,"label":p.label,"amount_paise":p.amount_paise,"winner_registration_id":p.winner_registration_id,"payout_status":p.payout_status} for p in db.query(TournamentPrize).filter(TournamentPrize.tournament_id==tid).order_by(TournamentPrize.place).all()]
def entry_rows(db, tid):
    entries=db.query(TournamentEntry,ScrimRegistration,User,Team).join(ScrimRegistration,ScrimRegistration.id==TournamentEntry.registration_id).join(User,User.id==ScrimRegistration.user_id).outerjoin(Team,Team.id==ScrimRegistration.team_id).filter(TournamentEntry.tournament_id==tid).order_by(TournamentEntry.seed).all()
    return [{"registration_id":e.registration_id,"seed":e.seed,"label":team.name if team else u.full_name} for e,r,u,team in entries]

def bracket_rows(db, tid):
    rows=db.query(Match).filter(Match.tournament_id==tid).order_by(Match.bracket_round,Match.bracket_position).all()
    ids={r.id for r in rows}; output=[]
    for m in rows:
        a=db.query(ScrimRegistration).filter(ScrimRegistration.id==m.participant_a_registration_id).first() if m.participant_a_registration_id else None
        b=db.query(ScrimRegistration).filter(ScrimRegistration.id==m.participant_b_registration_id).first() if m.participant_b_registration_id else None
        def label(reg):
            if not reg:return None
            team=db.query(Team).filter(Team.id==reg.team_id).first() if reg.team_id else None
            u=db.query(User).filter(User.id==reg.user_id).first()
            return team.name if team else u.full_name
        output.append({"id":m.id,"title":m.title,"round":m.round_name,"round_number":m.bracket_round,"position":m.bracket_position,"scheduled_at":m.scheduled_at,"status":m.status,"participant_a":label(a),"participant_b":label(b),"participant_a_registration_id":m.participant_a_registration_id,"participant_b_registration_id":m.participant_b_registration_id,"winner_registration_id":m.winner_registration_id})
    return output

@router.post("/api/organizer/tournaments/{tournament_id}/generate-bracket")
async def generate_bracket(tournament_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    t=db.query(Tournament).filter(Tournament.id==tournament_id).first()
    if not t: raise HTTPException(404,"Tournament not found")
    scrim=db.query(Scrim).filter(Scrim.id==t.scrim_id).first(); organizer_check(user,scrim)
    if t.status!="draft": raise HTTPException(409,"Bracket can only be generated from draft status")
    regs=db.query(ScrimRegistration).filter(ScrimRegistration.scrim_id==scrim.id,ScrimRegistration.status=="confirmed").order_by(ScrimRegistration.created_at, ScrimRegistration.id).all()
    if len(regs)<2: raise HTTPException(409,"At least two confirmed registrations are required")
    existing=db.query(Match).filter(Match.tournament_id==t.id).count()
    if existing: raise HTTPException(409,"Bracket has already been generated")
    for i,r in enumerate(regs,1): db.add(TournamentEntry(tournament_id=t.id,registration_id=r.id,seed=i,eliminated=False))
    # Single-elimination bracket: seeded entrants, round-one pairings, then scheduled placeholders.
    size=2**ceil(log2(len(regs))); rounds=int(log2(size)); start=datetime.fromisoformat(t.starts_at.replace("Z","+00:00"))
    if start.tzinfo is None: start=start.replace(tzinfo=timezone.utc)
    current=[r.id for r in regs]+[None]*(size-len(regs)); created=[]
    for rnd in range(1,rounds+1):
        count=size//(2**rnd)
        for pos in range(count):
            a=current[pos*2] if rnd==1 else None; b=current[pos*2+1] if rnd==1 else None
            dt=start+timedelta(minutes=t.interval_minutes*(rnd-1))
            m=Match(scrim_id=scrim.id,tournament_id=t.id,bracket_round=rnd,bracket_position=pos+1,title=f"{t.name} · Round {rnd} · Match {pos+1}",round_name=("Final" if rnd==rounds else "Semi-final" if rnd==rounds-1 else f"Round {rnd}"),scheduled_at=dt.isoformat(),status=("completed" if rnd==1 and a and not b else "upcoming"),lobby_visible=False,created_at=now(),updated_at=now(),participant_a_registration_id=a,participant_b_registration_id=b,winner_registration_id=(a if rnd==1 and a and not b else None))
            db.add(m); created.append(m)
    t.status="scheduled"
    for r in regs:
        for uid in participant_ids(db,r): notify(db,uid,"Tournament bracket generated",f"{t.name} bracket and match schedule are ready.",f"/tournaments/{t.id}")
    db.commit()
    for match in created:
        await publish_match_event(db,match,"bracket_scheduled",f"{match.title} is on the tournament schedule.")
    return {"status":"generated","entrants":len(regs),"bracket_size":size,"rounds":rounds,"matches_created":len(created),"bracket":bracket_rows(db,t.id)}

@router.get("/api/tournaments/me")
def my_tournaments(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    regs=db.query(ScrimRegistration).filter(ScrimRegistration.status=="confirmed").all(); scrim_ids=set()
    for r in regs:
        if user.id in participant_ids(db,r): scrim_ids.add(r.scrim_id)
    ts=db.query(Tournament,Scrim).join(Scrim,Scrim.id==Tournament.scrim_id).filter(Tournament.scrim_id.in_(scrim_ids)).all() if scrim_ids else []
    return [{**tournament_out(t,s),"bracket":bracket_rows(db,t.id),"prizes":prize_rows(db,t.id)} for t,s in ts]

@router.post("/api/organizer/tournaments/{tournament_id}/advance")
async def advance_bracket(tournament_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    t=db.query(Tournament).filter(Tournament.id==tournament_id).first()
    if not t: raise HTTPException(404,"Tournament not found")
    scrim=db.query(Scrim).filter(Scrim.id==t.scrim_id).first(); organizer_check(user,scrim)
    matches=db.query(Match).filter(Match.tournament_id==t.id).order_by(Match.bracket_round,Match.bracket_position).all()
    progressed=0
    changed_matches={}
    for m in matches:
        if m.status!="completed": continue
        winner_id=m.winner_registration_id
        if not winner_id:
            res=db.query(MatchResult).filter(MatchResult.match_id==m.id,MatchResult.is_winner.is_(True)).first()
            if not res: continue
            winner_id=res.registration_id; m.winner_registration_id=winner_id; progressed+=1; changed_matches[m.id]=m
        next_match=db.query(Match).filter(Match.tournament_id==t.id,Match.bracket_round==m.bracket_round+1,Match.bracket_position==ceil(m.bracket_position/2)).first()
        if next_match:
            if m.bracket_position%2: next_match.participant_a_registration_id=winner_id
            else: next_match.participant_b_registration_id=winner_id
            next_match.updated_at=now(); changed_matches[next_match.id]=next_match
        else:
            # Final winner receives champion prize assignment and closes the event.
            prize=db.query(TournamentPrize).filter(TournamentPrize.tournament_id==t.id,TournamentPrize.place==1).first()
            if prize: prize.winner_registration_id=winner_id; prize.payout_status="winner_assigned"
            t.status="completed"
    final=db.query(Match).filter(Match.tournament_id==t.id,Match.bracket_round==func.max(Match.bracket_round)).first() if False else None
    db.commit()
    for changed in changed_matches.values():
        await publish_match_event(db,changed,"bracket_advanced",f"Tournament bracket updated for {changed.title}.")
    return {"status":"advanced","matches_advanced":progressed,"bracket":bracket_rows(db,t.id),"prizes":prize_rows(db,t.id),"entries":entry_rows(db,t.id)}

@router.patch("/api/organizer/tournaments/{tournament_id}/prizes/{prize_id}")
def update_prize(tournament_id:int,prize_id:int,payload:dict,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    t=db.query(Tournament).filter(Tournament.id==tournament_id).first()
    if not t: raise HTTPException(404,"Tournament not found")
    scrim=db.query(Scrim).filter(Scrim.id==t.scrim_id).first(); organizer_check(user,scrim)
    p=db.query(TournamentPrize).filter(TournamentPrize.id==prize_id,TournamentPrize.tournament_id==t.id).first()
    if not p: raise HTTPException(404,"Prize not found")
    status=payload.get("payout_status",p.payout_status)
    if status not in {"unassigned","winner_assigned","pending","paid","on_hold"}: raise HTTPException(422,"Invalid payout status")
    if "amount_paise" in payload: p.amount_paise=max(0,min(int(payload["amount_paise"]),100000000))
    if "winner_registration_id" in payload:
        rid=payload["winner_registration_id"]
        if rid is not None and not db.query(TournamentEntry).filter(TournamentEntry.tournament_id==t.id,TournamentEntry.registration_id==int(rid)).first(): raise HTTPException(422,"Prize winner must be a tournament entrant")
        p.winner_registration_id=rid
    p.payout_status=status; p.updated_at=now(); db.commit(); return {"id":p.id,"place":p.place,"label":p.label,"amount_paise":p.amount_paise,"winner_registration_id":p.winner_registration_id,"payout_status":p.payout_status}

@router.get("/api/analytics/overview")
def analytics_overview(db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    if user.role not in {"organizer","admin"}: raise HTTPException(403,"Organizer access required")
    q=db.query(Scrim)
    if user.role!="admin": q=q.filter(Scrim.organizer_id==user.id)
    scrims=q.all(); ids=[s.id for s in scrims]
    regs=db.query(ScrimRegistration).filter(ScrimRegistration.scrim_id.in_(ids)).all() if ids else []
    matches=db.query(Match).filter(Match.scrim_id.in_(ids)).all() if ids else []
    results=db.query(MatchResult).join(Match,Match.id==MatchResult.match_id).filter(Match.scrim_id.in_(ids)).all() if ids else []
    total_fees=sum(r.amount_paise for r in regs if r.status in {"confirmed","pending_approval"})
    paid=sum(r.amount_paise for r in regs if r.status=="confirmed")
    return {"scrims":len(scrims),"registrations":len(regs),"confirmed":sum(r.status=="confirmed" for r in regs),"pending":sum(r.status in {"pending_approval","payment_review"} for r in regs),"matches":len(matches),"completed_matches":sum(m.status=="completed" for m in matches),"points_awarded":sum(r.points for r in results),"kills":sum(r.kills for r in results),"entry_value_paise":total_fees,"confirmed_value_paise":paid,"games":{g:sum(s.game==g for s in scrims) for g in sorted({s.game for s in scrims})}}

@router.get("/api/tournaments/{tournament_id}/bracket")
def public_bracket(tournament_id:int,db:Session=Depends(get_db)):
    t=db.query(Tournament).filter(Tournament.id==tournament_id).first()
    if not t: raise HTTPException(404,"Tournament not found")
    scrim=db.query(Scrim).filter(Scrim.id==t.scrim_id).first()
    return {**tournament_out(t,scrim),"bracket":bracket_rows(db,t.id),"prizes":prize_rows(db,t.id)}
