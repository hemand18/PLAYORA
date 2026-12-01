from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, desc, cast, Integer
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import (User, Team, TeamMembership, Scrim, ScrimRegistration, MatchResult,
    PlayerProfile, PlayerGameStat, XPTransaction, Achievement, UserAchievement,
    Reward, RewardRedemption, ReputationEvent, AdminAuditLog)
from .auth import get_current_user

router = APIRouter(tags=["player progression"])
def now(): return datetime.now(timezone.utc).isoformat()
def ensure_profile(db, user):
    p = db.query(PlayerProfile).filter_by(user_id=user.id).first()
    if not p:
        p = PlayerProfile(user_id=user.id, created_at=now(), updated_at=now()); db.add(p); db.flush()
    return p
def level_for(xp): return max(1, int(max(0, xp) ** 0.5 // 10) + 1)
def tier_for(score):
    return "Legend" if score >= 180 else "Elite" if score >= 150 else "Diamond" if score >= 130 else "Gold" if score >= 115 else "Silver" if score >= 100 else "Bronze"
def seed_catalog(db):
    achievements = [
      ("first_match","First Drop","Complete your first match","target",50,"matches",1),
      ("five_matches","Regular","Complete five matches","flame",100,"matches",5),
      ("first_win","First Victory","Win your first match","trophy",100,"wins",1),
      ("five_wins","Winning Habit","Win five matches","crown",250,"wins",5),
      ("hundred_kills","Century","Reach 100 kills","crosshair",200,"kills",100),
    ]
    for code,name,desc,icon,xp,kind,value in achievements:
        if not db.query(Achievement).filter_by(code=code).first(): db.add(Achievement(code=code,name=name,description=desc,icon=icon,xp_reward=xp,requirement_type=kind,requirement_value=value))
    rewards = [("profile_frame","Neon Profile Frame","A cosmetic profile frame","cosmetic",250,-1),("nameplate","Champion Nameplate","Show your competitive status","cosmetic",500,-1),("entry_voucher","Scrim Entry Voucher","Request a voucher from platform support","voucher",1000,100)]
    for code,name,desc,category,cost,stock in rewards:
        if not db.query(Reward).filter_by(code=code).first(): db.add(Reward(code=code,name=name,description=desc,category=category,xp_cost=cost,stock=stock,is_active=True))
    db.flush()

def aggregate_user(db, user_id, game=None):
    q = db.query(Scrim.game, func.count(MatchResult.id), func.coalesce(func.sum(MatchResult.kills),0), func.coalesce(func.sum(MatchResult.points),0), func.coalesce(func.sum(cast(MatchResult.is_winner, Integer)),0)).join(ScrimRegistration, ScrimRegistration.id == MatchResult.registration_id).join(Scrim, Scrim.id == ScrimRegistration.scrim_id).filter(ScrimRegistration.user_id == user_id)
    if game: q = q.filter(Scrim.game == game)
    return q.group_by(Scrim.game).all()

def award_achievements(db,user,stats):
    seed_catalog(db); db.flush()
    totals={"matches":sum(x.matches_played for x in stats),"wins":sum(x.wins for x in stats),"kills":sum(x.kills for x in stats)}
    earned=[]
    for a in db.query(Achievement).all():
        if totals.get(a.requirement_type,0) >= a.requirement_value and not db.query(UserAchievement).filter_by(user_id=user.id,achievement_id=a.id).first():
            db.add(UserAchievement(user_id=user.id,achievement_id=a.id,earned_at=now()))
            if a.xp_reward:
                key=f"achievement:{a.code}"
                if not db.query(XPTransaction).filter_by(user_id=user.id,source_key=key).first():
                    db.add(XPTransaction(user_id=user.id,amount=a.xp_reward,reason=f"Achievement: {a.name}",source_key=key,created_at=now()))
                    p=ensure_profile(db,user); p.xp += a.xp_reward
            earned.append(a.name)
    return earned

@router.get("/api/progression/me")
def my_progression(user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    p=ensure_profile(db,user)
    stats=db.query(PlayerGameStat).filter_by(user_id=user.id).all()
    earned=db.query(UserAchievement,Achievement).join(Achievement,Achievement.id==UserAchievement.achievement_id).filter(UserAchievement.user_id==user.id).all()
    xp_history=db.query(XPTransaction).filter_by(user_id=user.id).order_by(desc(XPTransaction.id)).limit(20).all()
    db.commit()
    return {"profile":profile_out(user,p),"stats":[stat_out(x) for x in stats],"achievements":[{"code":a.code,"name":a.name,"description":a.description,"icon":a.icon,"earned_at":ua.earned_at,"xp_reward":a.xp_reward} for ua,a in earned],"xp_history":[{"amount":x.amount,"reason":x.reason,"created_at":x.created_at} for x in xp_history],"reputation_history":[{"delta":x.delta,"score_after":x.score_after,"reason":x.reason,"created_at":x.created_at} for x in db.query(ReputationEvent).filter_by(user_id=user.id).order_by(desc(ReputationEvent.id)).limit(10).all()]}

def profile_out(user,p): return {"user_id":user.id,"full_name":user.full_name,"gamer_tag":p.gamer_tag,"bio":p.bio,"region":p.region,"favorite_game":p.favorite_game,"platform":p.platform,"social_link":p.social_link,"xp":p.xp,"level":level_for(p.xp),"reputation_score":p.reputation_score,"reputation_tier":tier_for(p.reputation_score)}
def stat_out(x): return {"game":x.game,"matches_played":x.matches_played,"wins":x.wins,"kills":x.kills,"points":x.points,"win_rate":round(x.wins/x.matches_played*100,1) if x.matches_played else 0,"kd_ratio":round(x.kills/x.matches_played,2) if x.matches_played else 0}

@router.patch("/api/progression/me/profile")
def update_profile(payload: dict, user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    allowed={"gamer_tag":40,"bio":500,"region":80,"favorite_game":40,"platform":40,"social_link":250}
    p=ensure_profile(db,user)
    for key,limit in allowed.items():
        if key in payload:
            value=str(payload[key] or "").strip()
            if len(value)>limit: raise HTTPException(422, f"{key} exceeds {limit} characters")
            setattr(p,key,value)
    p.updated_at=now(); db.commit(); return profile_out(user,p)

@router.post("/api/progression/sync")
def sync_stats(user: User=Depends(get_current_user), db: Session=Depends(get_db)):
    p=ensure_profile(db,user); groups=aggregate_user(db,user.id)
    for game,matches,kills,points,wins in groups:
        row=db.query(PlayerGameStat).filter_by(user_id=user.id,game=game).first()
        if not row: row=PlayerGameStat(user_id=user.id,game=game); db.add(row)
        row.matches_played=int(matches); row.kills=int(kills); row.points=int(points); row.wins=int(wins); row.updated_at=now()
    db.flush(); stats=db.query(PlayerGameStat).filter_by(user_id=user.id).all()
    # Award XP once per match-result row; repeated sync calls cannot duplicate grants.
    result_rows=db.query(MatchResult, ScrimRegistration).join(ScrimRegistration, ScrimRegistration.id==MatchResult.registration_id).filter(ScrimRegistration.user_id==user.id).all()
    for result,reg in result_rows:
        key=f"match-result:{result.id}"
        if not db.query(XPTransaction).filter_by(user_id=user.id,source_key=key).first():
            amount=max(10, int(result.points or 0)*2 + (50 if result.is_winner else 0))
            db.add(XPTransaction(user_id=user.id,amount=amount,reason=f"Match #{result.match_id} result",source_key=key,created_at=now())); p.xp += amount
    db.flush(); new_achievements=award_achievements(db,user,stats)
    db.commit()
    return {"message":"Competitive stats synchronized","stats_synced":len(groups),"new_achievements":new_achievements,"profile":profile_out(user,p)}

@router.get("/api/progression/players/{user_id}")
def public_player(user_id:int, db:Session=Depends(get_db)):
    user=db.query(User).filter_by(id=user_id,is_active=True).first()
    if not user: raise HTTPException(404,"Player not found")
    p=ensure_profile(db,user); stats=db.query(PlayerGameStat).filter_by(user_id=user_id).all()
    achievements=db.query(Achievement).join(UserAchievement,UserAchievement.achievement_id==Achievement.id).filter(UserAchievement.user_id==user_id).all(); db.commit()
    return {"profile":profile_out(user,p),"stats":[stat_out(x) for x in stats],"achievements":[{"name":a.name,"description":a.description,"icon":a.icon} for a in achievements]}

@router.get("/api/leaderboards/players")
def player_leaderboard(game:str|None=None, limit:int=Query(50,ge=1,le=100), db:Session=Depends(get_db)):
    q=db.query(PlayerGameStat,User,PlayerProfile).join(User,User.id==PlayerGameStat.user_id).outerjoin(PlayerProfile,PlayerProfile.user_id==User.id)
    if game: q=q.filter(PlayerGameStat.game==game)
    rows=q.order_by(desc(PlayerGameStat.points),desc(PlayerGameStat.wins),desc(PlayerGameStat.kills)).limit(limit).all()
    return [{"rank":i+1,"user_id":u.id,"player":(p.gamer_tag if p and p.gamer_tag else u.full_name),"game":s.game,"matches":s.matches_played,"wins":s.wins,"kills":s.kills,"points":s.points,"win_rate":round(s.wins/s.matches_played*100,1) if s.matches_played else 0,"xp":p.xp if p else 0,"reputation":tier_for(p.reputation_score if p else 100)} for i,(s,u,p) in enumerate(rows)]

@router.get("/api/leaderboards/teams")
def team_leaderboard(game:str|None=None, limit:int=Query(50,ge=1,le=100), db:Session=Depends(get_db)):
    q=db.query(Team,func.count(MatchResult.id).label("matches"),func.coalesce(func.sum(MatchResult.points),0).label("points"),func.coalesce(func.sum(MatchResult.kills),0).label("kills"),func.coalesce(func.sum(cast(MatchResult.is_winner,Integer)),0).label("wins")).join(ScrimRegistration,ScrimRegistration.team_id==Team.id).join(MatchResult,MatchResult.registration_id==ScrimRegistration.id)
    if game:q=q.filter(Team.game==game)
    rows=q.group_by(Team.id).order_by(desc("points"),desc("wins")).limit(limit).all()
    return [{"rank":i+1,"team_id":t.id,"team":t.name,"tag":t.tag,"game":t.game,"matches":m,"points":int(pt),"kills":int(k),"wins":int(w)} for i,(t,m,pt,k,w) in enumerate(rows)]

@router.get("/api/rewards")
def reward_catalog(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    seed_catalog(db); p=ensure_profile(db,user); rows=db.query(Reward).filter_by(is_active=True).all(); db.commit()
    return {"xp_balance":p.xp,"rewards":[{"id":r.id,"code":r.code,"name":r.name,"description":r.description,"category":r.category,"xp_cost":r.xp_cost,"stock":r.stock} for r in rows]}

@router.post("/api/rewards/{reward_id}/redeem")
def redeem_reward(reward_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    reward=db.query(Reward).filter_by(id=reward_id,is_active=True).with_for_update().first()
    if not reward: raise HTTPException(404,"Reward not found")
    p=ensure_profile(db,user)
    if p.xp<reward.xp_cost: raise HTTPException(400,"Not enough XP")
    if reward.stock==0: raise HTTPException(409,"Reward is out of stock")
    p.xp-=reward.xp_cost
    db.add(XPTransaction(user_id=user.id,amount=-reward.xp_cost,reason=f"Redeemed {reward.name}",source_key=f"redemption:{user.id}:{reward.id}:{now()}",created_at=now()))
    if reward.stock>0: reward.stock-=1
    redemption=RewardRedemption(user_id=user.id,reward_id=reward.id,xp_spent=reward.xp_cost,status="requested",created_at=now()); db.add(redemption); db.commit()
    return {"message":"Reward redemption requested","redemption_id":redemption.id,"status":redemption.status,"xp_balance":p.xp}


@router.post("/api/admin/reputation/{user_id}")
def adjust_reputation(user_id:int, payload:dict, admin:User=Depends(get_current_user), db:Session=Depends(get_db)):
    if admin.role != "admin": raise HTTPException(403,"Administrator access required")
    try: delta=int(payload.get("delta"))
    except (TypeError,ValueError): raise HTTPException(422,"delta must be an integer")
    reason=str(payload.get("reason") or "").strip()
    if delta == 0 or delta < -25 or delta > 25: raise HTTPException(422,"delta must be between -25 and 25 and cannot be zero")
    if len(reason)<8 or len(reason)>500: raise HTTPException(422,"Provide a reason between 8 and 500 characters")
    target=db.query(User).filter_by(id=user_id).first()
    if not target: raise HTTPException(404,"Player not found")
    profile=ensure_profile(db,target); profile.reputation_score=max(0,min(200,profile.reputation_score+delta)); profile.updated_at=now()
    db.add(ReputationEvent(user_id=user_id,actor_admin_id=admin.id,delta=delta,score_after=profile.reputation_score,reason=reason,created_at=now()))
    db.add(AdminAuditLog(admin_id=admin.id,action="reputation_adjusted",target_type="user",target_id=user_id,details=f"delta={delta}; score={profile.reputation_score}; reason={reason[:700]}",created_at=now()))
    db.commit()
    return {"user_id":user_id,"reputation_score":profile.reputation_score,"reputation_tier":tier_for(profile.reputation_score)}
