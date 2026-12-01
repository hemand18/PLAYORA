"""Promote an existing PLAYORA account to organizer. Run only from a trusted admin shell."""
import argparse
from app.database import SessionLocal
from app.models import User

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("email", help="Existing account email")
    args = parser.parse_args()
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == args.email.strip().lower()).first()
        if user is None:
            raise SystemExit("No account found. Ask the user to register first.")
        user.role = "organizer"
        db.commit()
        print(f"Promoted {user.email} to organizer.")
    finally:
        db.close()

if __name__ == "__main__":
    main()
