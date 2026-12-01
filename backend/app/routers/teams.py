from datetime import datetime, timezone
import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Team, TeamInvite, TeamMembership, User
from ..schemas import (
    InviteCreate, InviteOut, InviteResponse, MemberOut, SUPPORTED_GAMES,
    TeamCreate, TeamDetailOut, TeamOut,
)
from .auth import get_current_user

router = APIRouter(tags=["teams"])


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_invite_code(db: Session) -> str:
    alphabet = string.ascii_uppercase + string.digits
    for _ in range(12):
        code = "".join(secrets.choice(alphabet) for _ in range(7))
        if db.query(Team).filter(Team.invite_code == code).first() is None:
            return code
    raise HTTPException(status_code=500, detail="Could not create a unique team invite code")


def get_team_or_404(db: Session, team_id: int) -> Team:
    team = db.query(Team).filter(Team.id == team_id).first()
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found")
    return team


def require_captain(db: Session, team: Team, user: User):
    if team.captain_id != user.id:
        raise HTTPException(status_code=403, detail="Only the team captain can perform this action")


def team_summary(db: Session, team: Team, current_user: User | None = None) -> TeamOut:
    count = db.query(func.count(TeamMembership.id)).filter(TeamMembership.team_id == team.id).scalar() or 0
    membership = None
    if current_user:
        membership = db.query(TeamMembership).filter(
            TeamMembership.team_id == team.id,
            TeamMembership.user_id == current_user.id
        ).first()
    return TeamOut(
        id=team.id, name=team.name, tag=team.tag, game=team.game,
        description=team.description, region=team.region,
        captain_id=team.captain_id, invite_code=team.invite_code,
        created_at=team.created_at, member_count=count,
        my_role=membership.member_role if membership else None
    )


@router.post("/api/teams", response_model=TeamOut, status_code=status.HTTP_201_CREATED)
def create_team(payload: TeamCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # A user can captain one team per game; a user can join other teams as a member.
    already_captains = db.query(Team).filter(
        Team.captain_id == current_user.id, Team.game == payload.game
    ).first()
    if already_captains:
        raise HTTPException(status_code=409, detail=f"You already captain a {payload.game} team")
    team = Team(
        name=payload.name.strip(), tag=payload.tag.upper(), game=payload.game,
        description=payload.description.strip(), region=payload.region.strip(),
        captain_id=current_user.id, invite_code=make_invite_code(db), created_at=now_iso()
    )
    db.add(team)
    db.flush()
    db.add(TeamMembership(team_id=team.id, user_id=current_user.id, member_role="captain", joined_at=now_iso()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A team with these details could not be created")
    db.refresh(team)
    return team_summary(db, team, current_user)


@router.get("/api/teams", response_model=list[TeamOut])
def list_teams(
    game: str | None = Query(default=None),
    mine: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Team)
    if game:
        if game not in SUPPORTED_GAMES:
            raise HTTPException(status_code=422, detail="Unsupported game")
        query = query.filter(Team.game == game)
    if mine:
        query = query.join(TeamMembership, TeamMembership.team_id == Team.id).filter(
            TeamMembership.user_id == current_user.id
        )
    teams = query.order_by(Team.id.desc()).all()
    return [team_summary(db, team, current_user) for team in teams]


@router.get("/api/teams/{team_id}", response_model=TeamDetailOut)
def team_detail(team_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    team = get_team_or_404(db, team_id)
    membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == team.id, TeamMembership.user_id == current_user.id
    ).first()
    if membership is None:
        raise HTTPException(status_code=403, detail="Join this team to view its private roster")
    rows = db.query(TeamMembership, User).join(User, User.id == TeamMembership.user_id).filter(
        TeamMembership.team_id == team.id
    ).order_by(TeamMembership.id.asc()).all()
    members = [
        MemberOut(user_id=user.id, full_name=user.full_name, email=user.email,
                  member_role=membership_row.member_role, joined_at=membership_row.joined_at)
        for membership_row, user in rows
    ]
    base = team_summary(db, team, current_user).model_dump()
    return TeamDetailOut(**base, members=members)


@router.post("/api/teams/{team_id}/invites", response_model=InviteOut, status_code=201)
def invite_player(team_id: int, payload: InviteCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    team = get_team_or_404(db, team_id)
    require_captain(db, team, current_user)
    invitee = db.query(User).filter(User.email == payload.email.strip().lower(), User.is_active.is_(True)).first()
    if invitee is None:
        raise HTTPException(status_code=404, detail="No active PLAYORA account found with that email")
    if invitee.id == current_user.id:
        raise HTTPException(status_code=400, detail="You are already the captain of this team")
    if db.query(TeamMembership).filter(TeamMembership.team_id == team.id, TeamMembership.user_id == invitee.id).first():
        raise HTTPException(status_code=409, detail="This player is already on your roster")
    pending = db.query(TeamInvite).filter(
        TeamInvite.team_id == team.id, TeamInvite.invitee_id == invitee.id, TeamInvite.status == "pending"
    ).first()
    if pending:
        raise HTTPException(status_code=409, detail="An invitation is already pending for this player")
    invite = TeamInvite(team_id=team.id, inviter_id=current_user.id, invitee_id=invitee.id, status="pending", created_at=now_iso())
    db.add(invite)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An invitation already exists")
    db.refresh(invite)
    return InviteOut(id=invite.id, team_id=team.id, team_name=team.name, game=team.game,
                     inviter_name=current_user.full_name, status=invite.status, created_at=invite.created_at)


@router.get("/api/team-invites/me", response_model=list[InviteOut])
def my_invites(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = db.query(TeamInvite, Team, User).join(Team, Team.id == TeamInvite.team_id).join(
        User, User.id == TeamInvite.inviter_id
    ).filter(TeamInvite.invitee_id == current_user.id, TeamInvite.status == "pending").order_by(
        TeamInvite.id.desc()
    ).all()
    return [
        InviteOut(id=invite.id, team_id=team.id, team_name=team.name, game=team.game,
                  inviter_name=inviter.full_name, status=invite.status, created_at=invite.created_at)
        for invite, team, inviter in rows
    ]


@router.post("/api/team-invites/{invite_id}/respond")
def respond_to_invite(invite_id: int, payload: InviteResponse, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    invite = db.query(TeamInvite).filter(
        TeamInvite.id == invite_id, TeamInvite.invitee_id == current_user.id
    ).first()
    if invite is None:
        raise HTTPException(status_code=404, detail="Invitation not found")
    if invite.status != "pending":
        raise HTTPException(status_code=409, detail="This invitation has already been answered")
    if payload.action == "decline":
        invite.status = "declined"
        db.commit()
        return {"message": "Invitation declined"}
    team = get_team_or_404(db, invite.team_id)
    existing = db.query(TeamMembership).filter(
        TeamMembership.team_id == team.id, TeamMembership.user_id == current_user.id
    ).first()
    if existing is None:
        db.add(TeamMembership(team_id=team.id, user_id=current_user.id, member_role="member", joined_at=now_iso()))
    invite.status = "accepted"
    db.commit()
    return {"message": f"You joined {team.name}", "team_id": team.id}


@router.delete("/api/teams/{team_id}/members/{user_id}")
def remove_member(team_id: int, user_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    team = get_team_or_404(db, team_id)
    require_captain(db, team, current_user)
    if user_id == team.captain_id:
        raise HTTPException(status_code=400, detail="Captain cannot remove themselves. Transfer captaincy first (captain transfer is not enabled yet).")
    membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == team.id, TeamMembership.user_id == user_id
    ).first()
    if membership is None:
        raise HTTPException(status_code=404, detail="Player is not on this roster")
    db.delete(membership)
    db.commit()
    return {"message": "Player removed from the team"}
