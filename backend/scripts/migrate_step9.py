"""Create Step 9 progression tables. The API seeds catalog records on first use."""
from app.database import Base, engine
from app import models  # noqa: F401

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    print("PLAYORA Step 9 progression tables are ready. Achievements and rewards seed on first API request.")
