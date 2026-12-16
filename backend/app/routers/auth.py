import os
from collections import defaultdict
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    set_refresh_cookie,
    clear_refresh_cookie,
    CurrentUser,
)
from app.apple_auth import verify_apple_token, AppleTokenError
from app.database import get_db
from app.models import User
from app.schemas import UserCreate, UserLogin, UserResponse, TokenResponse, MessageResponse

router = APIRouter(prefix="/auth", tags=["auth"])

login_attempts: dict[str, list[datetime]] = defaultdict(list)
RATE_LIMIT_WINDOW_SECONDS = 60
MAX_ATTEMPTS_PER_WINDOW = 5


def check_rate_limit(email: str) -> None:
    """Check if login attempts are rate limited."""
    now = datetime.now(timezone.utc)
    cutoff = now.timestamp() - RATE_LIMIT_WINDOW_SECONDS

    login_attempts[email] = [t for t in login_attempts[email] if t.timestamp() > cutoff]

    if len(login_attempts[email]) >= MAX_ATTEMPTS_PER_WINDOW:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later.",
        )


def record_login_attempt(email: str) -> None:
    """Record a login attempt for rate limiting."""
    login_attempts[email].append(datetime.now(timezone.utc))


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    user_data: UserCreate,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
):
    existing = db.query(User).filter(User.email == user_data.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user = User(
        email=user_data.email,
        password_hash=hash_password(user_data.password),
        name=user_data.name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)
    set_refresh_cookie(response, refresh_token)

    return TokenResponse(access_token=access_token)


@router.post("/login", response_model=TokenResponse)
async def login(
    credentials: UserLogin,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
):
    check_rate_limit(credentials.email)

    user = db.query(User).filter(User.email == credentials.email).first()
    
    if not user:
        record_login_attempt(credentials.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    
    if user.password_hash is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This account uses Sign in with Apple. Please use that method to log in.",
        )
    
    if not verify_password(credentials.password, user.password_hash):
        record_login_attempt(credentials.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)
    set_refresh_cookie(response, refresh_token)

    return TokenResponse(access_token=access_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
):
    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No refresh token provided",
        )

    user_id = decode_token(refresh_token, "refresh")
    if user_id is None:
        clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    access_token = create_access_token(user.id)
    new_refresh_token = create_refresh_token(user.id)
    set_refresh_cookie(response, new_refresh_token)

    return TokenResponse(access_token=access_token)


@router.post("/logout", response_model=MessageResponse)
async def logout(response: Response):
    clear_refresh_cookie(response)
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: CurrentUser):
    return current_user


@router.delete("/me", response_model=MessageResponse)
async def delete_account(
    current_user: CurrentUser,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Delete the current user's account.
    
    This permanently deletes the user and all associated data including:
    - All workdays and their stops/legs
    - All saved locations
    - All position points
    
    This action cannot be undone. Required for App Store compliance (5.1.1(v)).
    """
    from app.models import Workday, Stop, Leg, SavedLocation, PositionPoint
    
    for workday in db.query(Workday).filter(Workday.user_id == current_user.id).all():
        db.query(Stop).filter(Stop.workday_id == workday.id).delete()
        db.query(Leg).filter(Leg.workday_id == workday.id).delete()
        db.query(SavedLocation).filter(SavedLocation.workday_id == workday.id).delete()
        db.query(PositionPoint).filter(PositionPoint.workday_id == workday.id).delete()
    
    db.query(Workday).filter(Workday.user_id == current_user.id).delete()
    
    db.delete(current_user)
    db.commit()
    
    clear_refresh_cookie(response)
    
    return MessageResponse(message="Account deleted successfully")


class AppleAuthRequest(BaseModel):
    identity_token: str
    user_name: str | None = None


@router.post("/apple", response_model=TokenResponse)
async def sign_in_with_apple(
    request_data: AppleAuthRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Sign in with Apple.
    
    Verifies the identity token against Apple's JWKS and either:
    - Returns tokens for an existing user with this Apple ID
    - Creates a new user and returns tokens
    
    The user_name is only provided on the first sign-in and should be stored.
    """
    client_id = os.getenv("APPLE_CLIENT_ID", "com.example.mileagetracker")
    
    try:
        claims = verify_apple_token(request_data.identity_token, client_id)
    except AppleTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Apple token verification failed: {e}",
        )
    
    apple_user_id = claims["sub"]
    email = claims.get("email")
    
    user = db.query(User).filter(User.apple_user_id == apple_user_id).first()
    
    if user:
        access_token = create_access_token(user.id)
        refresh_token = create_refresh_token(user.id)
        set_refresh_cookie(response, refresh_token)
        return TokenResponse(access_token=access_token)
    
    if email:
        existing_by_email = db.query(User).filter(User.email == email).first()
        if existing_by_email:
            existing_by_email.apple_user_id = apple_user_id
            db.commit()
            
            access_token = create_access_token(existing_by_email.id)
            refresh_token = create_refresh_token(existing_by_email.id)
            set_refresh_cookie(response, refresh_token)
            return TokenResponse(access_token=access_token)
    
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is required for new account creation",
        )
    
    user_name = request_data.user_name or email.split("@")[0]
    
    new_user = User(
        email=email,
        password_hash=None,
        name=user_name,
        apple_user_id=apple_user_id,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    access_token = create_access_token(new_user.id)
    refresh_token = create_refresh_token(new_user.id)
    set_refresh_cookie(response, refresh_token)
    
    return TokenResponse(access_token=access_token)
