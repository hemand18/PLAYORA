from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from ..database import SessionLocal, get_db, settings
from ..models import ChatMessage, ChatRoom, ChatRoomMember, Match, Scrim, ScrimRegistration, Team, TeamMembership, User
from ..realtime import hub
from .auth import get_current_user

router = APIRouter(tags=["chat and real-time"])

def now_iso(): return datetime.now(timezone.utc).isoformat()
def member(db, room_id, user_id):
    return db.query(ChatRoomMember).filter(ChatRoomMember.room_id==room_id, ChatRoomMember.user_id==user_id).first()
def add_member(db, room, user_id):
    if not member(db, room.id, user_id):
        db.add(ChatRoomMember(room_id=room.id,user_id=user_id,joined_at=now_iso(),last_read_at=now_iso()))
def room_out(db, room, user_id):
    last = db.query(ChatMessage).filter(ChatMessage.room_id==room.id).order_by(ChatMessage.id.desc()).first()
    membership = member(db, room.id, user_id)
    unread_q = db.query(ChatMessage).filter(ChatMessage.room_id==room.id, ChatMessage.sender_id!=user_id)
    if membership and membership.last_read_at:
        unread_q = unread_q.filter(ChatMessage.created_at > membership.last_read_at)
    unread = unread_q.count()
    title=room.title
    if room.room_type == "direct":
        try:
            peer_id=next(int(part) for part in room.scope_key.split(":") if int(part) != user_id)
            peer=db.query(User).filter(User.id==peer_id).first()
            if peer: title=peer.full_name
        except (ValueError, StopIteration): pass
    return {"id":room.id,"room_type":room.room_type,"title":title,"last_message":(last.body if last and not last.deleted_at else ""),"last_message_at":last.created_at if last else room.created_at,"unread_count":unread}

def can_access_room(db, room, user):
    if not member(db, room.id, user.id): return False
    if room.room_type == "team":
        try: require_team_member(db, int(room.scope_key), user.id); return True
        except HTTPException: return False
    if room.room_type == "match":
        try: require_match_access(db, int(room.scope_key), user); return True
        except HTTPException: return False
    return room.room_type == "direct"

def ensure_room(db, room_type, scope_key, title, creator_id, user_ids):
    room=db.query(ChatRoom).filter(ChatRoom.room_type==room_type,ChatRoom.scope_key==scope_key).first()
    if not room:
        room=ChatRoom(room_type=room_type,scope_key=scope_key,title=title,created_by=creator_id,created_at=now_iso(),is_active=True); db.add(room); db.flush()
    for uid in user_ids: add_member(db,room,uid)
    db.commit(); db.refresh(room); return room

def require_team_member(db, team_id, user_id):
    team=db.query(Team).filter(Team.id==team_id).first()
    if not team: raise HTTPException(404,"Team not found")
    if team.captain_id != user_id and not db.query(TeamMembership).filter(TeamMembership.team_id==team_id,TeamMembership.user_id==user_id).first():
        raise HTTPException(403,"Only team members can access team chat")
    ids={team.captain_id}; ids.update(x.user_id for x in db.query(TeamMembership).filter(TeamMembership.team_id==team_id).all())
    return team, ids

def require_match_access(db, match_id, user):
    match=db.query(Match).filter(Match.id==match_id).first()
    if not match: raise HTTPException(404,"Match not found")
    scrim_regs=db.query(ScrimRegistration).filter(ScrimRegistration.scrim_id==match.scrim_id,ScrimRegistration.status=="confirmed").all()
    ids=set()
    for reg in scrim_regs:
        ids.add(reg.user_id)
        if reg.team_id: ids.update(x.user_id for x in db.query(TeamMembership).filter(TeamMembership.team_id==reg.team_id).all())
    scrim_owner=db.query(Scrim).filter_by(id=match.scrim_id).first()
    if user.role=="admin" or (scrim_owner and scrim_owner.organizer_id==user.id): ids.add(user.id)
    if user.id not in ids: raise HTTPException(403,"Only confirmed participants and the match organizer can access match chat")
    return match, ids

@router.get("/api/chat/rooms")
def list_rooms(db:Session=Depends(get_db), user:User=Depends(get_current_user)):
    memberships=db.query(ChatRoomMember).filter(ChatRoomMember.user_id==user.id).all()
    rooms=[]
    for m in memberships:
        room=db.query(ChatRoom).filter(ChatRoom.id==m.room_id,ChatRoom.is_active.is_(True)).first()
        if room and can_access_room(db,room,user): rooms.append(room_out(db,room,user.id))
    return sorted(rooms,key=lambda x:x["last_message_at"],reverse=True)

@router.get("/api/chat/players")
def search_players(query:str,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    term=query.strip()
    if len(term)<2: return []
    q=db.query(User).filter(User.is_active.is_(True),User.id!=user.id)
    if term.isdigit():
        q=q.filter((User.full_name.ilike(f"%{term}%")) | (User.id==int(term)))
    else:
        q=q.filter(User.full_name.ilike(f"%{term}%"))
    return [{"id":u.id,"full_name":u.full_name,"role":u.role} for u in q.order_by(User.full_name.asc()).limit(10).all()]

@router.post("/api/chat/direct/{other_user_id}",status_code=201)
def direct_room(other_user_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    other=db.query(User).filter(User.id==other_user_id,User.is_active.is_(True)).first()
    if not other: raise HTTPException(404,"Player not found")
    if other.id==user.id: raise HTTPException(400,"You cannot start a chat with yourself")
    a,b=sorted([user.id,other.id]); room=ensure_room(db,"direct",f"{a}:{b}",other.full_name,user.id,[a,b])
    return room_out(db,room,user.id)

@router.post("/api/chat/team/{team_id}",status_code=201)
def team_room(team_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    team,ids=require_team_member(db,team_id,user.id)
    room=ensure_room(db,"team",str(team.id),f"{team.name} · Team chat",user.id,ids)
    return room_out(db,room,user.id)

@router.post("/api/chat/match/{match_id}",status_code=201)
def match_room(match_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    match,ids=require_match_access(db,match_id,user)
    room=ensure_room(db,"match",str(match.id),f"{match.title} · Match chat",user.id,ids)
    return room_out(db,room,user.id)

@router.get("/api/chat/rooms/{room_id}/messages")
def get_messages(room_id:int,before_id:int|None=None,limit:int=50,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    room=db.query(ChatRoom).filter(ChatRoom.id==room_id).first()
    if not room or not can_access_room(db,room,user): raise HTTPException(403,"Chat room access denied")
    q=db.query(ChatMessage,User.full_name).join(User,User.id==ChatMessage.sender_id).filter(ChatMessage.room_id==room_id)
    if before_id: q=q.filter(ChatMessage.id<before_id)
    rows=q.order_by(ChatMessage.id.desc()).limit(max(1,min(limit,100))).all()
    return [{"id":m.id,"room_id":m.room_id,"sender_id":m.sender_id,"sender_name":name,"body":"[message deleted]" if m.deleted_at else m.body,"created_at":m.created_at,"edited_at":m.edited_at,"is_mine":m.sender_id==user.id} for m,name in reversed(rows)]

@router.post("/api/chat/rooms/{room_id}/read")
def mark_read(room_id:int,db:Session=Depends(get_db),user:User=Depends(get_current_user)):
    m=member(db,room_id,user.id)
    room=db.query(ChatRoom).filter(ChatRoom.id==room_id).first()
    if not m or not room or not can_access_room(db,room,user): raise HTTPException(403,"Chat room access denied")
    m.last_read_at=now_iso(); db.commit(); return {"status":"read"}

@router.websocket("/ws")
async def websocket_endpoint(websocket:WebSocket, token:str, room_id:int|None=None):
    db=SessionLocal()
    joined_room=False
    try:
        origin=websocket.headers.get("origin")
        allowed_origins={settings.frontend_origin}
        if origin and origin not in allowed_origins:
            await websocket.close(code=4403); return
        try:
            payload=jwt.decode(token,settings.jwt_secret,algorithms=["HS256"]); uid=int(payload.get("sub",""))
        except (JWTError,ValueError,TypeError):
            await websocket.close(code=4401); return
        user=db.query(User).filter(User.id==uid,User.is_active.is_(True)).first()
        if not user:
            await websocket.close(code=4401); return
        room=None
        if room_id is not None:
            room=db.query(ChatRoom).filter(ChatRoom.id==room_id,ChatRoom.is_active.is_(True)).first()
            if not room or not can_access_room(db,room,user):
                await websocket.close(code=4403); return
        await hub.connect(websocket,f"user:{uid}")
        if room:
            await hub.connect(websocket,f"room:{room.id}",accept=False)
            joined_room=True
        await websocket.send_json({"type":"connected","user_id":uid,"room_id":room_id})
        if room: await hub.publish(f"room:{room.id}",{"type":"presence","user_id":uid,"status":"online"})
        recent_messages=[]
        while True:
            data=await websocket.receive_json()
            try:
                jwt.decode(token,settings.jwt_secret,algorithms=["HS256"])
            except JWTError:
                await websocket.close(code=4401); break
            if not db.query(User.is_active).filter(User.id==uid).scalar():
                await websocket.close(code=4401); break
            if not isinstance(data, dict):
                await websocket.send_json({"type":"error","message":"Invalid event payload"}); continue
            event=data.get("type")
            if event=="ping":
                await websocket.send_json({"type":"pong","at":now_iso()}); continue
            if not room: continue
            if not can_access_room(db,room,user):
                await websocket.close(code=4403); break
            if event=="typing":
                await hub.publish(f"room:{room.id}",{"type":"typing","user_id":uid,"name":user.full_name,"active":bool(data.get("active",True))}); continue
            if event!="message": continue
            body=str(data.get("body","")).strip()
            if not body or len(body)>2000: 
                await websocket.send_json({"type":"error","message":"Messages must contain 1–2000 characters"}); continue
            # Basic per-connection flood control; distributed deployments should add shared rate limiting.
            stamp=datetime.now(timezone.utc)
            recent_messages=[t for t in recent_messages if (stamp-t).total_seconds()<10]
            if len(recent_messages)>=8:
                await websocket.send_json({"type":"error","message":"Slow down before sending another message"}); continue
            recent_messages.append(stamp)
            msg=ChatMessage(room_id=room.id,sender_id=uid,body=body,message_type="text",created_at=now_iso())
            db.add(msg); db.commit(); db.refresh(msg)
            event_out={"type":"message","message":{"id":msg.id,"room_id":room.id,"sender_id":uid,"sender_name":user.full_name,"body":msg.body,"created_at":msg.created_at}}
            await hub.publish(f"room:{room.id}",event_out)
            # Notify all other room members over their user socket.
            for target in db.query(ChatRoomMember).filter(ChatRoomMember.room_id==room.id,ChatRoomMember.user_id!=uid).all():
                target_user=db.query(User).filter(User.id==target.user_id,User.is_active.is_(True)).first()
                if target_user and can_access_room(db,room,target_user):
                    await hub.publish(f"user:{target.user_id}",{"type":"chat_notification","room_id":room.id,"sender_name":user.full_name,"preview":body[:120]})
    except WebSocketDisconnect:
        pass
    except Exception:
        try: await websocket.close(code=1011)
        except Exception: pass
    finally:
        hub.disconnect(websocket)
        if joined_room and room_id is not None:
            await hub.publish(f"room:{room_id}",{"type":"presence","user_id":locals().get("uid"),"status":"offline"})
        db.close()
