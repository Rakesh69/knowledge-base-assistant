from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AuthenticationError, ConflictError
from app.core.security import hash_password, verify_password
from app.models import Role, User

logger = logging.getLogger(__name__)

# Compared against when the email is unknown, so response time doesn't reveal valid emails.
_DUMMY_HASH = hash_password("not-a-real-password")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalize_email(email)))


def create_user(db: Session, *, email: str, name: str, password: str, role: Role) -> User:
    if get_by_email(db, email):
        raise ConflictError("An account with this email already exists.")
    user = User(
        email=normalize_email(email),
        name=name.strip(),
        password_hash=hash_password(password),
        role=role,
    )
    db.add(user)
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = get_by_email(db, email)
    valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    if not user or not valid or not user.is_active:
        raise AuthenticationError("Invalid email or password.")
    return user


def seed_admin(db: Session, settings: Settings) -> None:
    """Create the configured admin account if it does not exist yet (idempotent)."""
    if not settings.admin_email or not settings.admin_password:
        return
    if get_by_email(db, settings.admin_email):
        return
    create_user(
        db,
        email=settings.admin_email,
        name="Administrator",
        password=settings.admin_password,
        role=Role.ADMIN,
    )
    logger.info("Created admin account %s", settings.admin_email)
