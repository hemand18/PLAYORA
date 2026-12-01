"""Create PLAYORA Step 10 social graph, recruitment and community feed tables."""
from app.database import Base, engine
import app.models  # noqa: F401 — register all models

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    print("PLAYORA Step 10 tables are ready. Back up your database before production migrations.")
