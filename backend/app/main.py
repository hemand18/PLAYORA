
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine, settings
from .routers.scrims import router as scrims_router
from .routers.auth import router as auth_router
from .routers.teams import router as teams_router
from .routers.registrations import router as registrations_router
from .routers.matches import router as matches_router
from .routers.tournaments import router as tournaments_router
from .routers.admin import router as admin_router
from .routers.trust import router as trust_router
from .routers.chat import router as chat_router
from .routers.progression import router as progression_router
from .routers.community import router as community_router
from .routers.monetization import router as monetization_router


app = FastAPI(
    title="PLAYORA API",
    version="0.2.0",
    description="PLAYORA esports scrims, tournaments, trust and real-time communications API"
)

# CORS configuration
origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "FRONTEND_ORIGIN",
        "https://frontend-r2l6.vercel.app"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database initialization
Base.metadata.create_all(bind=engine)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "PLAYORA API"}


# Register routers
app.include_router(scrims_router)
app.include_router(auth_router)
app.include_router(teams_router)
app.include_router(registrations_router)
app.include_router(matches_router)
app.include_router(tournaments_router)
app.include_router(admin_router)
app.include_router(trust_router)
app.include_router(chat_router)
app.include_router(progression_router)
app.include_router(community_router)
app.include_router(monetization_router)
