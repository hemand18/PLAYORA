from pydantic import BaseModel, ConfigDict, Field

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


from typing import Literal

class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["player", "team", "organizer"] = "player"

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
