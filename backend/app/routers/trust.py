from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Match, ScrimRegistration, CheatReport, Dispute, Payment, RefundCase
from .auth import get_current_user
router=APIRouter(prefix="/api",tags=["trust and safety"])
def now(): return datetime.now(timezone.utc).isoformat()
class CheatIn(BaseModel): reported_user_id:int; match_id:int|None=None; category:str="suspicious_gameplay"; description:str=Field(min_length=10,max_length=2000); evidence_url:str|None=None
class DisputeIn(BaseModel): match_id:int; reason:str; description:str=Field(min_length=10,max_length=2000)
@router.post("/reports/cheating",status_code=201)
def report_cheating(p:CheatIn,db:Session=Depends(get_db),u:User=Depends(get_current_user)):
    if p.reported_user_id==u.id: raise HTTPException(400,"You cannot report your own account")
    if not db.query(User).filter(User.id==p.reported_user_id).first(): raise HTTPException(404,"Reported user not found")
    if p.match_id and not db.query(Match).filter(Match.id==p.match_id).first(): raise HTTPException(404,"Match not found")
    r=CheatReport(reporter_id=u.id,reported_user_id=p.reported_user_id,match_id=p.match_id,category=p.category[:40],description=p.description,evidence_url=p.evidence_url,status="open",created_at=now())
    db.add(r);db.commit();db.refresh(r);return {"id":r.id,"status":r.status}
@router.post("/matches/{match_id}/disputes",status_code=201)
def open_dispute(match_id:int,p:DisputeIn,db:Session=Depends(get_db),u:User=Depends(get_current_user)):
    m=db.query(Match).filter(Match.id==match_id).first()
    if not m: raise HTTPException(404,"Match not found")
    reg=db.query(ScrimRegistration).filter(ScrimRegistration.scrim_id==m.scrim_id,ScrimRegistration.user_id==u.id,ScrimRegistration.status=="confirmed").first()
    if not reg and u.role!="admin": raise HTTPException(403,"Only confirmed participants can dispute a match")
    if p.match_id!=match_id: raise HTTPException(422,"Match ID mismatch")
    if db.query(Dispute).filter(Dispute.match_id==match_id,Dispute.opened_by==u.id,Dispute.status.in_(["open","investigating"])).first(): raise HTTPException(409,"You already have an open dispute for this match")
    d=Dispute(match_id=match_id,opened_by=u.id,reason=p.reason[:80],description=p.description,status="open",created_at=now())
    db.add(d);db.commit();db.refresh(d);return {"id":d.id,"status":d.status}

class RefundIn(BaseModel):
    payment_id:int
    reason:str=Field(min_length=5,max_length=1000)
@router.post("/refunds/request",status_code=201)
def request_refund(p:RefundIn,db:Session=Depends(get_db),u:User=Depends(get_current_user)):
    payment=db.query(Payment).join(ScrimRegistration, ScrimRegistration.id==Payment.registration_id).filter(Payment.id==p.payment_id,ScrimRegistration.user_id==u.id).first()
    if not payment: raise HTTPException(404,"Payment not found for your account")
    if payment.status!="paid": raise HTTPException(409,"Only captured payments can be refunded")
    existing=db.query(RefundCase).filter(RefundCase.payment_id==payment.id,RefundCase.status.notin_(["rejected","failed"])).first()
    if existing: raise HTTPException(409,"A refund request already exists")
    case=RefundCase(payment_id=payment.id,requested_by=u.id,amount_paise=payment.amount_paise,reason=p.reason,status="requested",created_at=now(),updated_at=now())
    db.add(case);db.commit();db.refresh(case);return {"id":case.id,"status":case.status,"amount_paise":case.amount_paise}
