import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func
from ..database import get_db
from ..models import (User, SubscriptionPlan, UserSubscription, BillingPayment, Wallet, WalletTransaction, Referral, PromoCode, CouponRedemption, AdminAuditLog)
from .auth import get_current_user

router = APIRouter(tags=["subscriptions and monetization"])
def stamp(): return datetime.now(timezone.utc).isoformat()
def admin_only(user:User=Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(403,"Administrator access required")
    return user

class PromoIn(BaseModel):
    code:str=Field(min_length=3,max_length=40); description:str=""
    discount_type:str="percent"; discount_value:int=Field(ge=1)
    max_discount_paise:int=0; min_order_paise:int=0; max_uses:int=0; per_user_limit:int=1
    starts_at:str; ends_at:str; is_active:bool=True

@router.get("/api/billing/plans")
def plans(db:Session=Depends(get_db)):
    rows=db.query(SubscriptionPlan).filter_by(is_active=True).order_by(SubscriptionPlan.sort_order).all()
    return [{"id":p.id,"code":p.code,"name":p.name,"description":p.description,"price_paise":p.price_paise,"duration_days":p.duration_days,"features":json.loads(p.features_json or "[]"),"availability":"coming_soon" if p.price_paise else "available"} for p in rows]

@router.get("/api/billing/me")
def billing_me(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    wallet=db.query(Wallet).filter_by(user_id=user.id).first()
    sub=db.query(UserSubscription).filter_by(user_id=user.id,status="active").order_by(UserSubscription.id.desc()).first()
    plan=db.query(SubscriptionPlan).filter_by(id=sub.plan_id).first() if sub else None
    referral=db.query(Referral).filter_by(referrer_id=user.id).count()
    return {"wallet_balance_paise":wallet.balance_paise if wallet else 0,"subscription":{"status":sub.status,"plan":plan.name if plan else None,"ends_at":sub.ends_at} if sub else None,"referral_count":referral,"transactions_status":"coming_soon"}

@router.get("/api/billing/wallet/transactions")
def wallet_transactions(limit:int=50,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    rows=db.query(WalletTransaction).filter_by(user_id=user.id).order_by(WalletTransaction.id.desc()).limit(max(1,min(limit,100))).all()
    return [{"id":r.id,"amount_paise":r.amount_paise,"type":r.transaction_type,"description":r.description,"created_at":r.created_at} for r in rows]

# Explicit disabled endpoints keep older clients from initiating any financial operation.
def coming_soon():
    raise HTTPException(status_code=503,detail="PLAYORA transactions are coming soon. No payment has been initiated or recorded.")

@router.post("/api/billing/wallet/topup")
def wallet_topup_disabled(user:User=Depends(get_current_user)):
    return coming_soon()

@router.post("/api/billing/checkout")
def subscription_checkout_disabled(user:User=Depends(get_current_user)):
    return coming_soon()

@router.post("/api/billing/subscribe-wallet")
def subscribe_wallet_disabled(user:User=Depends(get_current_user)):
    return coming_soon()

@router.post("/api/billing/promo/validate")
def validate_promo_disabled(user:User=Depends(get_current_user)):
    return coming_soon()

@router.get("/api/billing/referral")
def referral_info(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    code=f"PLAY{user.id:06d}"
    rows=db.query(Referral).filter_by(referrer_id=user.id).order_by(Referral.id.desc()).all()
    return {"code":code,"reward_paise":5000,"transactions_status":"coming_soon","referrals":[{"id":r.id,"referred_user_id":r.referred_user_id,"status":r.status,"reward_paise":r.reward_paise,"created_at":r.created_at} for r in rows]}

@router.post("/api/billing/referral/apply",status_code=201)
def apply_referral(payload:dict,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    code=str(payload.get("code") or "").strip().upper()
    if not code.startswith("PLAY") or not code[4:].isdigit(): raise HTTPException(422,"Invalid referral code")
    referrer=db.query(User).filter_by(id=int(code[4:]),is_active=True).first()
    if not referrer or referrer.id==user.id: raise HTTPException(400,"Referral code cannot be used")
    if db.query(Referral).filter_by(referred_user_id=user.id).first(): raise HTTPException(409,"Referral already applied")
    row=Referral(referrer_id=referrer.id,referred_user_id=user.id,code=code,status="pending",reward_paise=5000,created_at=stamp());db.add(row);db.commit()
    return {"id":row.id,"status":"pending","message":"Referral linked. Referral credits will be available when PLAYORA transactions launch."}

@router.get("/api/admin/monetization/overview")
def monetization_overview(db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    return {"gross_revenue_paise":0,"paid_orders":0,"active_subscriptions":db.query(UserSubscription).filter_by(status="active").count(),"wallet_liability_paise":db.query(func.coalesce(func.sum(Wallet.balance_paise),0)).scalar() or 0,"wallet_topups_paise":0,"referrals_rewarded":db.query(Referral).filter_by(status="rewarded").count(),"promo_redemptions":db.query(CouponRedemption).count(),"transactions_status":"coming_soon"}

@router.get("/api/admin/monetization/payments")
def monetization_payments(db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    return []

@router.get("/api/admin/monetization/promos")
def promos(db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    return [{"id":p.id,"code":p.code,"description":p.description,"discount_type":p.discount_type,"discount_value":p.discount_value,"max_uses":p.max_uses,"is_active":p.is_active,"redemptions":db.query(CouponRedemption).filter_by(promo_id=p.id).count()} for p in db.query(PromoCode).order_by(PromoCode.id.desc()).all()]

@router.post("/api/admin/monetization/promos",status_code=201)
def create_promo(payload:PromoIn,db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    code=payload.code.strip().upper()
    if payload.discount_type not in {"percent","fixed"}: raise HTTPException(422,"discount_type must be percent or fixed")
    if payload.discount_type=="percent" and payload.discount_value>100: raise HTTPException(422,"Percentage discount cannot exceed 100")
    if db.query(PromoCode).filter_by(code=code).first(): raise HTTPException(409,"Promo code already exists")
    p=PromoCode(**payload.model_dump(exclude={"code"}),code=code);db.add(p);db.flush()
    db.add(AdminAuditLog(admin_id=admin.id,action="promo_created",target_type="promo",target_id=p.id,details=code,created_at=stamp()));db.commit()
    return {"id":p.id,"code":p.code,"is_active":p.is_active,"message":"Promo saved for launch; redemption is coming soon."}

@router.patch("/api/admin/monetization/promos/{promo_id}")
def update_promo(promo_id:int,payload:dict,db:Session=Depends(get_db),admin:User=Depends(admin_only)):
    p=db.query(PromoCode).filter_by(id=promo_id).first()
    if not p: raise HTTPException(404,"Promo code not found")
    if "is_active" in payload: p.is_active=bool(payload["is_active"])
    db.add(AdminAuditLog(admin_id=admin.id,action="promo_updated",target_type="promo",target_id=p.id,details=f"active={p.is_active}",created_at=stamp()));db.commit()
    return {"id":p.id,"is_active":p.is_active}
