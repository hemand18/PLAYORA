from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import Base, engine, settings
from .routers.scrims import router as scrims_router
from .routers.auth import router as auth_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="PLAYORA API", version="0.1.0", description="Esports scrims platform API")

origins = [settings.frontend_origin]
if settings.frontend_origin != "http://localhost:5173":
    origins.append("http://localhost:5173")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "PLAYORA API"}

app.include_router(scrims_router)
app.include_router(auth_router)
