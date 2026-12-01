"""Additive Step 7 migration. Back up the database before running."""
from app.database import Base, engine
from app import models  # noqa: F401 - register all metadata

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    print("Step 7 tables created where missing. Existing tables were not altered.")
