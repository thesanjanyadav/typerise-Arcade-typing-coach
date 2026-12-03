"""Authentication, password hashing, and httpOnly cookie session helpers."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from passlib.context import CryptContext
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, SignupRequest, UserPublic
from app.services.coins import is_pro_active, remaining_pro_days

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
SESSION_COOKIE_NAME = "typerise_session"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 7  # 7 days

_serializer = URLSafeTimedSerializer(settings.secret_key, salt="typerise-session")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return pwd_context.verify(plain_password, password_hash)


def create_session_token(user_id: int) -> str:
    """Create a signed session token encoding the user id."""
    return _serializer.dumps({"uid": user_id})


def decode_session_token(token: str) -> int | None:
    """Verify and decode a signed session token, returning user_id or None."""
    try:
        payload = _serializer.loads(token, max_age=SESSION_MAX_AGE_SECONDS)
    except (BadSignature, SignatureExpired):
        return None
    uid = payload.get("uid") if isinstance(payload, dict) else None
    return uid if isinstance(uid, int) else None


def set_session_cookie(response: Response, user_id: int) -> None:
    """Attach the signed httpOnly session cookie to the HTTP response."""
    token = create_session_token(user_id)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=SESSION_MAX_AGE_SECONDS,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Remove the session cookie on logout."""
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def serialize_user(user: User) -> UserPublic:
    """Convert ORM User into public response schema without password_hash."""
    active_pro = is_pro_active(user.pro_expiry)
    return UserPublic(
        id=user.id,
        name=user.name,
        email=user.email,
        coins=user.coins,
        pro_expiry=user.pro_expiry,
        is_pro=active_pro,
        pro_days_remaining=remaining_pro_days(user.pro_expiry),
        is_admin=user.is_admin,
        created_at=user.created_at,
    )


def get_current_user_optional(
    request: Request, db: Session = Depends(get_db)
) -> User | None:
    """Return the authenticated User from the session cookie, or None."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    user_id = decode_session_token(token)
    if user_id is None:
        return None
    return db.query(User).filter(User.id == user_id).first()


def get_current_user(
    user: User | None = Depends(get_current_user_optional),
) -> User:
    """Require an authenticated user or raise HTTP 401."""
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    return user


def require_pro_user(user: User = Depends(get_current_user)) -> User:
    """Require an active Pro subscription or raise HTTP 403."""
    if not is_pro_active(user.pro_expiry):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Active Pro subscription required to access this feature.",
        )
    return user


def require_admin_user(user: User = Depends(get_current_user)) -> User:
    """Require an admin user or raise HTTP 403."""
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return user


router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, response: Response, db: Session = Depends(get_db)) -> UserPublic:
    """Register a new user account and start an authenticated session."""
    normalized_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        coins=0,
        is_admin=False,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None
    db.refresh(user)
    set_session_cookie(response, user.id)
    return serialize_user(user)


@router.post("/login", response_model=UserPublic)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> UserPublic:
    """Authenticate an existing user with email and password."""
    normalized_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    set_session_cookie(response, user.id)
    return serialize_user(user)


@router.post("/logout")
def logout(response: Response) -> dict[str, str]:
    """Clear the session cookie."""
    clear_session_cookie(response)
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserPublic)
def get_me(user: User = Depends(get_current_user)) -> UserPublic:
    """Return the currently authenticated user's profile."""
    return serialize_user(user)


@router.get("/session")
def get_session(user: User | None = Depends(get_current_user_optional)) -> dict[str, UserPublic | None]:
    """Return current session user if logged in, or null for guest visitors."""
    return {"user": serialize_user(user) if user else None}
