"""Grant administrator access to an existing account from a trusted terminal."""
import argparse
from sqlalchemy import select
from backend.app.database import SessionLocal, init_db
from backend.app.models import User


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["promote", "demote"])
    parser.add_argument("email")
    args = parser.parse_args()
    init_db()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
        if user is None:
            parser.error("No account found. Register through the web interface first.")
        user.role = "admin" if args.action == "promote" else "student"
        db.commit()
        print(f"{user.email}: {user.role}")


if __name__ == "__main__":
    main()
