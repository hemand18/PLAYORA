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
