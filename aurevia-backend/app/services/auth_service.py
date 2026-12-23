from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password, create_access_token
from app.models.user import User
from app.schemas.user import UserCreate


class AuthError(Exception):
    """Raised for any auth failure; routes translate this into HTTP errors."""


def register_user(db: Session, payload: UserCreate) -> User:
    normalized_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise AuthError("An account with this email already exists.")

    user = User(
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        role="citizen",
        display_name=payload.display_name.strip() if payload.display_name else None,
        is_active=True,
        must_change_password=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    normalized_email = email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not verify_password(password, user.hashed_password) or not user.is_active:
        raise AuthError("Invalid email or password.")
    return user


def create_token_for_user(user: User) -> str:
    return create_access_token(subject=user.id, role=user.role)
