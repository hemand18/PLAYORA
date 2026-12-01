from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

SUPPORTED_GAMES = {"BGMI", "Free Fire", "Valorant", "Call of Duty Mobile"}


class ScrimOut(BaseModel):
    id: int
    game: str
    title: str
    mode: str
    map_name: str
    starts_at: str
    slots_total: int
    slots_filled: int
    prize_label: str
    entry_fee_paise: int
    is_published: bool
    model_config = ConfigDict(from_attributes=True)


class ScrimCreate(BaseModel):
    game: str
    title: str = Field(min_length=3, max_length=120)
    mode: str
    map_name: str = "TBA"
    starts_at: str
    slots_total: int = Field(gt=0, le=100)
    prize_label: str = "TBA"
    entry_fee_paise: int = Field(default=0, ge=0)


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["player", "team"] = "player"


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class TeamCreate(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    tag: str = Field(min_length=2, max_length=8, pattern=r"^[A-Za-z0-9]+$")
    game: Literal["BGMI", "Free Fire", "Valorant", "Call of Duty Mobile"]
    description: str = Field(default="", max_length=300)
    region: str = Field(default="India", min_length=2, max_length=80)


class TeamOut(BaseModel):
    id: int
    name: str
    tag: str
    game: str
    description: str
    region: str
    captain_id: int
    invite_code: str
    created_at: str
    member_count: int = 0
    my_role: str | None = None


class MemberOut(BaseModel):
    user_id: int
    full_name: str
    email: str
    member_role: str
    joined_at: str


class TeamDetailOut(TeamOut):
    members: list[MemberOut]


class InviteCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)


class InviteOut(BaseModel):
    id: int
    team_id: int
    team_name: str
    game: str
    inviter_name: str
    status: str
    created_at: str


class InviteResponse(BaseModel):
    action: Literal["accept", "decline"]


class ScrimCreate(BaseModel):
    game: Literal["BGMI", "Free Fire", "Valorant", "Call of Duty Mobile"]
    title: str = Field(min_length=3, max_length=120)
    mode: str = Field(min_length=2, max_length=80)
    map_name: str = Field(default="TBA", max_length=80)
    starts_at: str = Field(min_length=8, max_length=40)
    slots_total: int = Field(gt=0, le=500)
    prize_label: str = Field(default="TBA", max_length=80)
    entry_fee_paise: int = Field(default=0, ge=0, le=100000000)
    registration_type: Literal["solo", "team", "both"] = "team"
    requires_approval: bool = False
    description: str = Field(default="", max_length=1000)
    rules: str = Field(default="", max_length=3000)


class ScrimOut(BaseModel):
    id: int
    game: str
    title: str
    mode: str
    map_name: str
    starts_at: str
    slots_total: int
    slots_filled: int
    prize_label: str
    entry_fee_paise: int
    is_published: bool
    registration_type: str = "team"
    requires_approval: bool = False
    description: str = ""
    rules: str = ""
    organizer_id: int | None = None
    model_config = ConfigDict(from_attributes=True)


class RegistrationCreate(BaseModel):
    registration_type: Literal["solo", "team"]
    team_id: int | None = None


class RegistrationOut(BaseModel):
    id: int
    scrim_id: int
    scrim_title: str
    game: str
    registration_type: str
    team_name: str | None = None
    status: str
    amount_paise: int
    created_at: str


class PaymentOrderOut(BaseModel):
    registration_id: int
    order_id: str
    amount: int
    currency: str
    key_id: str
    checkout_name: str = "PLAYORA"
    checkout_description: str
