"""Apply additive Step 6 schema changes to an existing PLAYORA database.

Run from backend/: python -m scripts.migrate_step6
Back up the database before running this script in production.
"""
from sqlalchemy import inspect, text
from app.database import Base, engine
from app import models  # noqa: F401 - registers all mapped tables

# Creates the new tournament tables and indexes where they do not exist.
Base.metadata.create_all(bind=engine)

columns = {
    "tournament_id": "INTEGER REFERENCES tournaments(id) ON DELETE SET NULL",
    "bracket_round": "INTEGER",
    "bracket_position": "INTEGER",
    "participant_a_registration_id": "INTEGER REFERENCES scrim_registrations(id) ON DELETE SET NULL",
    "participant_b_registration_id": "INTEGER REFERENCES scrim_registrations(id) ON DELETE SET NULL",
    "winner_registration_id": "INTEGER REFERENCES scrim_registrations(id) ON DELETE SET NULL",
}
existing = {c["name"] for c in inspect(engine).get_columns("matches")}
with engine.begin() as conn:
    for name, definition in columns.items():
        if name not in existing:
            conn.execute(text(f"ALTER TABLE matches ADD COLUMN {name} {definition}"))
    for name in ("tournament_id",):
        conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_matches_{name} ON matches ({name})"))
print("PLAYORA Step 6 database migration completed.")
