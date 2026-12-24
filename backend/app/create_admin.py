"""Create the first administrator:  python -m app.create_admin you@plant.local

Asks for the password so that it never appears in source code, shell history or logs.
"""
import getpass
import sys

from app.api.auth import MIN_PASSWORD_LENGTH, normalise_email
from app.core.security import get_password_hash
from app.database.models import AuditLog, User
from app.database.migrate import upgrade
from app.database.session import SessionLocal

def main() -> int:
    if len(sys.argv) != 2 or "@" not in sys.argv[1]:
        print("Usage: python -m app.create_admin EMAIL", file=sys.stderr)
        return 2
    email = normalise_email(sys.argv[1])
    upgrade()
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == email).first():
            print(f"{email} already has an account. Nothing was changed.", file=sys.stderr)
            return 1
        password = getpass.getpass(f"Password (at least {MIN_PASSWORD_LENGTH} characters): ")
        if len(password) < MIN_PASSWORD_LENGTH:
            print("The password is too short. Nothing was changed.", file=sys.stderr)
            return 1
        if password != getpass.getpass("Repeat password: "):
            print("The passwords do not match. Nothing was changed.", file=sys.stderr)
            return 1
        user = User(email=email, hashed_password=get_password_hash(password), full_name="Administrator",
                    role="ADMIN", department="IT & Security", is_active=True)
        db.add(user)
        db.flush()
        db.add(AuditLog(user_id=user.id, action="ADMIN_CREATED", resource=f"User:{email}",
                        details="Created from the server command line"))
        db.commit()
        print(f"Administrator {email} created.")
        return 0
    finally:
        db.close()

if __name__ == "__main__":
    sys.exit(main())
