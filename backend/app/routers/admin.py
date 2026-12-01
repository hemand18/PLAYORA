from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func
from ..database import get_db
from ..models import User, Scrim, ScrimRegistration, Payment, Match, Tournament, CheatReport, Dispute, RefundCase, AdminAuditLog, Notification
from .auth import get_current_user

router = APIRouter(prefix="/api/admin", tags=["platform administration"])
def now(): return datetime.now(timezone.utc).isoformat()
def admin_only(user: User = Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(status_code=403, detail="Administrator access required")
    return user
def audit(db, admin, action, kind, ident, details=""):
    db.add(AdminAuditLog(admin_id=admin.id, action=action, target_type=kind, target_id=ident, details=details[:1000], created_at=now()))
def notify(db, user_id, title, message, category="admin"):
    db.add(Notification(user_id=user_id,title=title,message=message,category=category,created_at=now()))

class UserUpdate(BaseModel):
    role: str | None = None
    is_active: bool | None = None
class CaseUpdate(BaseModel):
    status: str
    note: str = Field(default="", max_length=1000)
class RefundCreate(BaseModel):
    payment_id: int
    reason: str = Field(min_length=5, max_length=1000)

@router.get("/overview")
def overview(db: Session=Depends(get_db), admin: User=Depends(admin_only)):
    return {"users":db.query(User).count(),"active_users":db.query(User).filter(User.is_active.is_(True)).count(),"organizers":db.query(User).filter(User.role=="organizer").count(),"scrims":db.query(Scrim).count(),"registrations":db.query(ScrimRegistration).count(),"matches":db.query(Match).count(),"tournaments":db.query(Tournament).count(),"open_cheat_reports":db.query(CheatReport).filter(CheatReport.status=="open").count(),"open_disputes":db.query(Dispute).filter(Dispute.status=="open").count(),"refund_requests":db.query(RefundCase).filter(RefundCase.status.in_(["requested","approved"])).count(),"paid_value_paise":db.query(func.coalesce(func.sum(Payment.amount_paise),0)).filter(Payment.status=="paid").scalar() or 0}

@router.get("/users")
def users(q: str="", role: str="", db: Session=Depends(get_db), admin: User=Depends(admin_only)):
    query=db.query(User)
    if q: query=query.filter((User.email.ilike(f"%{q}%")) | (User.full_name.ilike(f"%{q}%")))
    if role: query=query.filter(User.role==role)
    return [{"id":u.id,"full_name":u.full_name,"email":u.email,"role":u.role,"is_active":u.is_active} for u in query.order_by(User.id.desc()).limit(200).all()]

@router.patch("/users/{user_id}")
def update_user(user_id:int, payload:UserUpdate, db:Session=Depends(get_db), admin:User=Depends(admin_only)):
    u=db.query(User).filter(User.id==user_id).first()
    if not u: raise HTTPException(404,"User not found")
    if u.id==admin.id and payload.is_active is False: raise HTTPException(400,"You cannot disable your own account")
    if payload.role is not None:
        if payload.role not in {"player","team","organizer","admin"}: raise HTTPException(422,"Invalid role")
        if u.role=="admin" and payload.role!="admin": raise HTTPException(400,"Admin role changes require a separate break-glass process")
        u.role=payload.role
    if payload.is_active is not None: u.is_active=payload.is_active
    audit(db,admin,"user_updated","user",u.id,f"role={u.role}; active={u.is_active}")
    db.commit(); return {"id":u.id,"role":u.role,"is_active":u.is_active}

@router.get("/cheat-reports")
def cheat_reports(db:Session=Depends(get_db), admin:User=Depends(admin_only)):
    rows=db.query(CheatReport).order_by(CheatReport.id.desc()).limit(300).all()
    return [{"id":r.id,"reporter_id":r.reporter_id,"reported_user_id":r.reported_user_id,"match_id":r.match_id,"category":r.category,"description":r.description,"evidence_url":r.evidence_url,"status":r.status,"admin_notes":r.admin_notes,"created_at":r.created_at} for r in rows]

@router.patch("/cheat-reports/{report_id}")
def resolve_cheat(report_id:int,payload:CaseUpdate,db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    if payload.status not in {"investigating","dismissed","substantiated"}: raise HTTPException(422,"Invalid report status")
    r=db.query(CheatReport).filter(CheatReport.id==report_id).first()
    if not r: raise HTTPException(404,"Report not found")
    r.status=payload.status;r.admin_notes=payload.note;r.resolved_at=now() if payload.status in {"dismissed","substantiated"} else None
    if payload.status=="substantiated":
        target=db.query(User).filter(User.id==r.reported_user_id).first()
        if target: notify(db,target.id,"Fair-play review outcome","A report concerning your account was substantiated. Contact support if you believe this is incorrect.")
    audit(db,admin,"cheat_report_updated","cheat_report",r.id,payload.status);db.commit();return {"id":r.id,"status":r.status}

@router.get("/disputes")
def disputes(db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    return [{"id":d.id,"match_id":d.match_id,"opened_by":d.opened_by,"reason":d.reason,"description":d.description,"status":d.status,"resolution":d.resolution,"created_at":d.created_at} for d in db.query(Dispute).order_by(Dispute.id.desc()).limit(300).all()]

@router.patch("/disputes/{dispute_id}")
def resolve_dispute(dispute_id:int,payload:CaseUpdate,db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    if payload.status not in {"investigating","resolved","rejected"}: raise HTTPException(422,"Invalid dispute status")
    d=db.query(Dispute).filter(Dispute.id==dispute_id).first()
    if not d: raise HTTPException(404,"Dispute not found")
    d.status=payload.status;d.resolution=payload.note;d.resolved_by=admin.id;d.resolved_at=now() if payload.status in {"resolved","rejected"} else None
    notify(db,d.opened_by,"Match dispute updated",payload.note or f"Your dispute is now {payload.status}.")
    audit(db,admin,"dispute_updated","dispute",d.id,payload.status);db.commit();return {"id":d.id,"status":d.status}

@router.post("/refunds",status_code=201)
def request_refund(payload:RefundCreate,db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    payment=db.query(Payment).filter(Payment.id==payload.payment_id).first()
    if not payment: raise HTTPException(404,"Payment not found")
    if payment.status!="paid": raise HTTPException(409,"Only captured payments can be refunded")
    existing=db.query(RefundCase).filter(RefundCase.payment_id==payment.id,RefundCase.status.notin_(["rejected","failed"])).first()
    if existing: raise HTTPException(409,"An active refund case already exists")
    reg=db.query(ScrimRegistration).filter(ScrimRegistration.id==payment.registration_id).first()
    case=RefundCase(payment_id=payment.id,requested_by=reg.user_id,amount_paise=payment.amount_paise,reason=payload.reason,status="requested",created_at=now(),updated_at=now())
    db.add(case);db.flush();audit(db,admin,"refund_requested","refund",case.id,payload.reason);db.commit();return {"id":case.id,"status":case.status,"amount_paise":case.amount_paise}

@router.get("/refunds")
def refunds(db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    return [{"id":r.id,"payment_id":r.payment_id,"requested_by":r.requested_by,"amount_paise":r.amount_paise,"reason":r.reason,"status":r.status,"gateway_refund_id":r.gateway_refund_id,"admin_note":r.admin_note,"created_at":r.created_at} for r in db.query(RefundCase).order_by(RefundCase.id.desc()).limit(300).all()]

@router.patch("/refunds/{refund_id}")
def update_refund(refund_id:int,payload:CaseUpdate,db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    if payload.status not in {"approved","processing","paid","rejected","failed"}: raise HTTPException(422,"Invalid refund status")
    r=db.query(RefundCase).filter(RefundCase.id==refund_id).first()
    if not r: raise HTTPException(404,"Refund case not found")
    if payload.status=="paid": raise HTTPException(400,"Refund payouts are unavailable while PLAYORA transactions are coming soon.")
    r.status=payload.status;r.admin_note=payload.note;r.updated_at=now()
    notify(db,r.requested_by,"Refund request updated",payload.note or f"Refund request status: {payload.status}.")
    audit(db,admin,"refund_updated","refund",r.id,payload.status);db.commit();return {"id":r.id,"status":r.status}

@router.get("/audit-logs")
def audit_logs(db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    return [{"id":x.id,"admin_id":x.admin_id,"action":x.action,"target_type":x.target_type,"target_id":x.target_id,"details":x.details,"created_at":x.created_at} for x in db.query(AdminAuditLog).order_by(AdminAuditLog.id.desc()).limit(300).all()]
