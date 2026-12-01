from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, func, desc
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import (User, PlayerProfile, PlayerGameStat, Team, TeamMembership,
    FriendRequest, UserFollow, TeamRecruitment, RecruitmentApplication,
    SocialPost, SocialPostLike, SocialPostComment)
from .auth import get_current_user

router = APIRouter(tags=["community and matchmaking"])
def now(): return datetime.now(timezone.utc).isoformat()
def player_label(db, uid):
    u=db.query(User).filter_by(id=uid).first(); p=db.query(PlayerProfile).filter_by(user_id=uid).first()
    return {"user_id":uid,"name":p.gamer_tag if p and p.gamer_tag else (u.full_name if u else "Player"),"region":p.region if p else "India","favorite_game":p.favorite_game if p else "BGMI","level":(int(max(0,p.xp)**0.5//10)+1) if p else 1}

def is_friend(db,a,b):
    return db.query(FriendRequest).filter(FriendRequest.status=="accepted",or_((FriendRequest.sender_id==a)&(FriendRequest.receiver_id==b),(FriendRequest.sender_id==b)&(FriendRequest.receiver_id==a))).first() is not None

@router.get("/api/community/search")
def global_search(q:str=Query(min_length=1,max_length=80), kind:str="all", game:str|None=None, limit:int=Query(20,ge=1,le=50), user:User=Depends(get_current_user), db:Session=Depends(get_db)):
    term=f"%{q.strip()}%"; out={"players":[],"teams":[]}
    if kind in ("all","players"):
        rows=db.query(User,PlayerProfile).outerjoin(PlayerProfile,PlayerProfile.user_id==User.id).filter(User.is_active.is_(True),or_(User.full_name.ilike(term),PlayerProfile.gamer_tag.ilike(term))).limit(limit).all()
        out["players"]=[{**player_label(db,u.id),"is_following":db.query(UserFollow).filter_by(follower_id=user.id,followed_id=u.id).first() is not None,"is_friend":is_friend(db,user.id,u.id)} for u,p in rows if u.id!=user.id]
    if kind in ("all","teams"):
        tq=db.query(Team).filter(or_(Team.name.ilike(term),Team.tag.ilike(term)))
        if game:tq=tq.filter(Team.game==game)
        out["teams"]=[{"team_id":t.id,"name":t.name,"tag":t.tag,"game":t.game,"region":t.region,"members":db.query(func.count(TeamMembership.id)).filter_by(team_id=t.id).scalar() or 0} for t in tq.limit(limit).all()]
    return out

@router.post("/api/community/friends/{target_id}")
def send_friend_request(target_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    if target_id==user.id: raise HTTPException(400,"You cannot add yourself")
    target=db.query(User).filter_by(id=target_id,is_active=True).first()
    if not target: raise HTTPException(404,"Player not found")
    existing=db.query(FriendRequest).filter(or_((FriendRequest.sender_id==user.id)&(FriendRequest.receiver_id==target_id),(FriendRequest.sender_id==target_id)&(FriendRequest.receiver_id==user.id))).first()
    if existing:
        if existing.status=="accepted": return {"status":"accepted","message":"You are already friends"}
        if existing.status=="pending" and existing.receiver_id==user.id:
            existing.status="accepted"; existing.updated_at=now(); db.commit(); return {"status":"accepted","message":"Friend request accepted"}
        if existing.status=="declined":
            existing.sender_id=user.id; existing.receiver_id=target_id; existing.status="pending"; existing.updated_at=now(); db.commit()
            return {"request_id":existing.id,"status":"pending","message":"Friend request sent again"}
        raise HTTPException(409,"A friend request already exists")
    row=FriendRequest(sender_id=user.id,receiver_id=target_id,status="pending",created_at=now(),updated_at=now()); db.add(row); db.commit()
    return {"request_id":row.id,"status":row.status}

@router.get("/api/community/friends")
def friends(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    rows=db.query(FriendRequest).filter(or_((FriendRequest.sender_id==user.id),(FriendRequest.receiver_id==user.id))).order_by(desc(FriendRequest.id)).all(); result=[]
    for r in rows:
        other=r.receiver_id if r.sender_id==user.id else r.sender_id
        result.append({**player_label(db,other),"request_id":r.id,"status":r.status,"direction":"outgoing" if r.sender_id==user.id else "incoming"})
    return result

@router.patch("/api/community/friends/{request_id}")
def respond_friend(request_id:int,payload:dict,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    row=db.query(FriendRequest).filter_by(id=request_id,receiver_id=user.id,status="pending").first()
    if not row: raise HTTPException(404,"Incoming friend request not found")
    action=payload.get("action")
    if action not in ("accept","decline"): raise HTTPException(422,"action must be accept or decline")
    row.status="accepted" if action=="accept" else "declined"; row.updated_at=now(); db.commit(); return {"status":row.status}

@router.delete("/api/community/friends/{target_id}")
def remove_friend(target_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    rows=db.query(FriendRequest).filter(FriendRequest.status=="accepted",or_((FriendRequest.sender_id==user.id)&(FriendRequest.receiver_id==target_id),(FriendRequest.sender_id==target_id)&(FriendRequest.receiver_id==user.id))).all()
    for r in rows: db.delete(r)
    db.commit(); return {"removed":bool(rows)}

@router.post("/api/community/follow/{target_id}")
def follow(target_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    if target_id==user.id: raise HTTPException(400,"You cannot follow yourself")
    if not db.query(User).filter_by(id=target_id,is_active=True).first(): raise HTTPException(404,"Player not found")
    row=db.query(UserFollow).filter_by(follower_id=user.id,followed_id=target_id).first()
    if row: db.delete(row); action="unfollowed"
    else: db.add(UserFollow(follower_id=user.id,followed_id=target_id,created_at=now())); action="followed"
    db.commit(); return {"status":action}

@router.get("/api/community/following")
def following(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    rows=db.query(UserFollow).filter_by(follower_id=user.id).order_by(desc(UserFollow.id)).all()
    return [player_label(db,r.followed_id) for r in rows]

@router.get("/api/community/matchmaking")
def matchmaking(game:str=Query(min_length=2,max_length=40),region:str|None=None,limit:int=Query(20,ge=1,le=50),user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    me=db.query(PlayerProfile).filter_by(user_id=user.id).first(); my_stat=db.query(PlayerGameStat).filter_by(user_id=user.id,game=game).first()
    my_level=int(max(0,me.xp)**0.5//10)+1 if me else 1; my_kd=(my_stat.kills/my_stat.matches_played) if my_stat and my_stat.matches_played else 0
    q=db.query(User,PlayerProfile,PlayerGameStat).outerjoin(PlayerProfile,PlayerProfile.user_id==User.id).outerjoin(PlayerGameStat,(PlayerGameStat.user_id==User.id)&(PlayerGameStat.game==game)).filter(User.id!=user.id,User.is_active.is_(True))
    if region:q=q.filter(PlayerProfile.region.ilike(region))
    rows=q.limit(200).all(); ranked=[]
    for u,p,s in rows:
        if p and p.favorite_game and p.favorite_game.lower()!=game.lower() and not s: continue
        lvl=int(max(0,p.xp)**0.5//10)+1 if p else 1; kd=(s.kills/s.matches_played) if s and s.matches_played else 0
        region_match=bool(me and p and me.region.lower()==p.region.lower()); level_gap=abs(my_level-lvl); kd_gap=abs(my_kd-kd)
        score=max(0,100-level_gap*8-min(30,kd_gap*12)+(12 if region_match else 0)+(10 if is_friend(db,user.id,u.id) else 0))
        ranked.append({**player_label(db,u.id),"game":game,"matches":s.matches_played if s else 0,"wins":s.wins if s else 0,"kills":s.kills if s else 0,"kd_ratio":round(kd,2),"match_score":round(score),"reason":"Similar level and competitive activity" if level_gap<=2 else "Potential growth partner"})
    return sorted(ranked,key=lambda x:(-x["match_score"],-x["wins"],-x["kills"]))[:limit]

@router.post("/api/community/recruitments")
def create_recruitment(payload:dict,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    try: team_id=int(payload.get("team_id")); minimum=max(1,min(100,int(payload.get("minimum_level",1))))
    except (TypeError,ValueError): raise HTTPException(422,"Valid team_id and minimum_level required")
    team=db.query(Team).filter_by(id=team_id).first()
    if not team: raise HTTPException(404,"Team not found")
    if team.captain_id!=user.id: raise HTTPException(403,"Only the team captain can recruit")
    role=str(payload.get("role_needed") or "Flexible player").strip(); desc=str(payload.get("description") or "").strip()
    if len(role)>60 or len(desc)>700: raise HTTPException(422,"Recruitment text is too long")
    row=TeamRecruitment(team_id=team.id,created_by=user.id,game=team.game,role_needed=role,description=desc,region=str(payload.get("region") or team.region)[:80],minimum_level=minimum,status="open",created_at=now()); db.add(row); db.commit()
    return {"id":row.id,"team_id":team.id,"team":team.name,"game":row.game,"role_needed":role,"description":desc,"region":row.region,"minimum_level":minimum,"status":row.status}

@router.get("/api/community/recruitments")
def list_recruitments(game:str|None=None,region:str|None=None,db:Session=Depends(get_db)):
    q=db.query(TeamRecruitment,Team).join(Team,Team.id==TeamRecruitment.team_id).filter(TeamRecruitment.status=="open")
    if game:q=q.filter(TeamRecruitment.game==game)
    if region:q=q.filter(TeamRecruitment.region.ilike(region))
    return [{"id":r.id,"team_id":t.id,"team":t.name,"tag":t.tag,"game":r.game,"role_needed":r.role_needed,"description":r.description,"region":r.region,"minimum_level":r.minimum_level,"status":r.status,"applications":db.query(func.count(RecruitmentApplication.id)).filter_by(recruitment_id=r.id).scalar() or 0} for r,t in q.order_by(desc(TeamRecruitment.id)).limit(100).all()]

@router.post("/api/community/recruitments/{recruitment_id}/apply")
def apply_recruitment(recruitment_id:int,payload:dict,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    r=db.query(TeamRecruitment).filter_by(id=recruitment_id,status="open").first()
    if not r: raise HTTPException(404,"Recruitment is closed or unavailable")
    p=db.query(PlayerProfile).filter_by(user_id=user.id).first(); lvl=int(max(0,p.xp)**0.5//10)+1 if p else 1
    if lvl<r.minimum_level: raise HTTPException(403,"Your player level does not meet this recruitment requirement")
    if db.query(TeamMembership).filter_by(team_id=r.team_id,user_id=user.id).first(): raise HTTPException(409,"You are already on this team")
    if db.query(RecruitmentApplication).filter_by(recruitment_id=r.id,user_id=user.id).first(): raise HTTPException(409,"You have already applied")
    msg=str(payload.get("message") or "").strip()
    if len(msg)>500: raise HTTPException(422,"Application message is too long")
    a=RecruitmentApplication(recruitment_id=r.id,user_id=user.id,message=msg,status="pending",created_at=now()); db.add(a); db.commit(); return {"application_id":a.id,"status":a.status}

@router.get("/api/community/recruitments/{recruitment_id}/applications")
def recruitment_applications(recruitment_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    r=db.query(TeamRecruitment).filter_by(id=recruitment_id).first()
    if not r: raise HTTPException(404,"Recruitment not found")
    team=db.query(Team).filter_by(id=r.team_id).first()
    if team.captain_id!=user.id: raise HTTPException(403,"Only the captain can view applications")
    return [{"id":a.id,"player":player_label(db,a.user_id),"message":a.message,"status":a.status,"created_at":a.created_at} for a in db.query(RecruitmentApplication).filter_by(recruitment_id=r.id).order_by(desc(RecruitmentApplication.id)).all()]

@router.patch("/api/community/applications/{application_id}")
def review_application(application_id:int,payload:dict,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    a=db.query(RecruitmentApplication).filter_by(id=application_id,status="pending").first()
    if not a: raise HTTPException(404,"Pending application not found")
    r=db.query(TeamRecruitment).filter_by(id=a.recruitment_id).first(); team=db.query(Team).filter_by(id=r.team_id).first()
    if team.captain_id!=user.id: raise HTTPException(403,"Only the team captain can review applications")
    action=payload.get("action")
    if action not in ("accept","decline"): raise HTTPException(422,"action must be accept or decline")
    a.status="accepted" if action=="accept" else "declined"
    if action=="accept":
        if db.query(TeamMembership).filter_by(team_id=team.id,user_id=a.user_id).first(): raise HTTPException(409,"Player already belongs to this team")
        db.add(TeamMembership(team_id=team.id,user_id=a.user_id,member_role="member",joined_at=now()))
    db.commit(); return {"status":a.status,"team_id":team.id}

@router.post("/api/community/feed")
def create_post(payload:dict,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    body=str(payload.get("body") or "").strip(); game=str(payload.get("game") or "General")[:40]; kind=str(payload.get("post_type") or "update")[:20]
    if not body or len(body)>1200: raise HTTPException(422,"Post must contain 1–1200 characters")
    row=SocialPost(user_id=user.id,body=body,game=game,post_type=kind,created_at=now()); db.add(row); db.commit(); return {"id":row.id,"body":row.body,"game":row.game,"post_type":row.post_type,"created_at":row.created_at}

@router.get("/api/community/feed")
def get_feed(limit:int=Query(40,ge=1,le=100),user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    rows=db.query(SocialPost).order_by(desc(SocialPost.id)).limit(limit).all(); out=[]
    for p in rows:
        author=player_label(db,p.user_id)
        out.append({"id":p.id,"author":author,"body":p.body,"game":p.game,"post_type":p.post_type,"created_at":p.created_at,"likes":db.query(func.count(SocialPostLike.id)).filter_by(post_id=p.id).scalar() or 0,"comments":db.query(func.count(SocialPostComment.id)).filter_by(post_id=p.id).scalar() or 0,"liked":db.query(SocialPostLike).filter_by(post_id=p.id,user_id=user.id).first() is not None})
    return out

@router.post("/api/community/feed/{post_id}/like")
def toggle_like(post_id:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    if not db.query(SocialPost).filter_by(id=post_id).first(): raise HTTPException(404,"Post not found")
    row=db.query(SocialPostLike).filter_by(post_id=post_id,user_id=user.id).first()
    if row: db.delete(row); liked=False
    else: db.add(SocialPostLike(post_id=post_id,user_id=user.id,created_at=now())); liked=True
    db.commit(); return {"liked":liked}

@router.post("/api/community/feed/{post_id}/comments")
def comment(post_id:int,payload:dict,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    if not db.query(SocialPost).filter_by(id=post_id).first(): raise HTTPException(404,"Post not found")
    body=str(payload.get("body") or "").strip()
    if not body or len(body)>500: raise HTTPException(422,"Comment must contain 1–500 characters")
    row=SocialPostComment(post_id=post_id,user_id=user.id,body=body,created_at=now()); db.add(row); db.commit(); return {"id":row.id,"body":body,"author":player_label(db,user.id),"created_at":row.created_at}

@router.get("/api/community/feed/{post_id}/comments")
def list_comments(post_id:int,db:Session=Depends(get_db)):
    if not db.query(SocialPost).filter_by(id=post_id).first(): raise HTTPException(404,"Post not found")
    return [{"id":c.id,"body":c.body,"author":player_label(db,c.user_id),"created_at":c.created_at} for c in db.query(SocialPostComment).filter_by(post_id=post_id).order_by(SocialPostComment.id).limit(100).all()]
