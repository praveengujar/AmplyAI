"""
Authentication API Routes
Handles user registration, login, and JWT token management
"""

from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Form
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, EmailStr

from app.core.database import get_db_session
from app.core.config import settings
from app.core.logging import security_logger
from app.services.auth import AuthService
from app.services.email import EmailService
from app.schemas.auth import (
    UserCreate,
    UserResponse,
    Token,
    PasswordResetRequest,
    PasswordReset,
    ChangePassword,
)

router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db_session),
):
    """Register a new user"""
    auth_service = AuthService(db)

    try:
        # Check if user already exists
        existing_user = await auth_service.get_user_by_email(user_data.email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )

        # Validate password confirmation
        if user_data.password != user_data.confirm_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Passwords do not match"
            )

        # Create user
        user = await auth_service.create_user(user_data)

        # Generate access token
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = auth_service.create_access_token(
            data={"sub": str(user.id)}, expires_delta=access_token_expires
        )

        # Send verification email
        email_service = EmailService()
        await email_service.send_verification_email(user.email, user.email_verification_token)

        security_logger.log_auth_attempt(user.email, True, "register")

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": user
        }

    except HTTPException:
        raise
    except Exception as e:
        security_logger.log_auth_attempt(user_data.email, False, "register")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db_session),
):
    """Login user with email and password"""
    auth_service = AuthService(db)

    try:
        # Authenticate user
        user = await auth_service.authenticate_user(form_data.username, form_data.password)
        if not user:
            security_logger.log_auth_attempt(form_data.username, False, "login")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Check if user is active
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Account is deactivated"
            )

        # Generate access token
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = auth_service.create_access_token(
            data={"sub": str(user.id)}, expires_delta=access_token_expires
        )

        # Update last login
        await auth_service.update_last_login(user.id)

        security_logger.log_auth_attempt(user.email, True, "login")

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": user
        }

    except HTTPException:
        raise
    except Exception as e:
        security_logger.log_auth_attempt(form_data.username, False, "login")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )


@router.get("/me", response_model=UserResponse)
async def get_current_user(
    current_user = Depends(AuthService.get_current_user)
):
    """Get current authenticated user"""
    return current_user


@router.post("/logout")
async def logout(
    current_user = Depends(AuthService.get_current_user)
):
    """Logout user (in a real implementation, you might blacklist the token)"""
    return {"message": "Successfully logged out"}


@router.post("/verify-email")
async def verify_email(
    token: str = Form(...),
    db: AsyncSession = Depends(get_db_session),
):
    """Verify user email address"""
    auth_service = AuthService(db)

    try:
        await auth_service.verify_email(token)
        return {"message": "Email verified successfully"}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/resend-verification")
async def resend_verification(
    current_user = Depends(AuthService.get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Resend email verification"""
    if current_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already verified"
        )

    email_service = EmailService()
    await email_service.send_verification_email(
        current_user.email,
        current_user.email_verification_token
    )

    return {"message": "Verification email sent"}


@router.post("/password-reset/request")
async def request_password_reset(
    request: PasswordResetRequest,
    db: AsyncSession = Depends(get_db_session),
):
    """Request password reset"""
    auth_service = AuthService(db)

    try:
        reset_token = await auth_service.create_password_reset_token(request.email)

        email_service = EmailService()
        await email_service.send_password_reset_email(request.email, reset_token)

        return {"message": "Password reset email sent"}
    except Exception:
        # Don't reveal if email exists or not
        return {"message": "Password reset email sent"}


@router.post("/password-reset/confirm")
async def reset_password(
    reset_data: PasswordReset,
    db: AsyncSession = Depends(get_db_session),
):
    """Reset password with token"""
    if reset_data.new_password != reset_data.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match"
        )

    auth_service = AuthService(db)

    try:
        await auth_service.reset_password(reset_data.token, reset_data.new_password)
        return {"message": "Password reset successfully"}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/change-password")
async def change_password(
    password_data: ChangePassword,
    current_user = Depends(AuthService.get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Change password for authenticated user"""
    if password_data.new_password != password_data.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match"
        )

    auth_service = AuthService(db)

    # Verify current password
    if not current_user.verify_password(password_data.current_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )

    try:
        await auth_service.change_password(current_user.id, password_data.new_password)
        return {"message": "Password changed successfully"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password change failed"
        )