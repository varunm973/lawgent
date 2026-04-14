"""
Authentication API Endpoints
============================

Enterprise authentication with:
- JWT access/refresh tokens
- MFA (TOTP)
- Session management
- Rate limiting
"""

from datetime import datetime, timedelta, timezone
from typing import Annotated, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditLogger
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    TOTPManager,
    generate_device_fingerprint,
    generate_secure_token,
    hash_password,
    token_manager,
    verify_password,
)
from app.models.users import User, UserSession, UserStatus

router = APIRouter(prefix="/auth", tags=["Authentication"])

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
security = HTTPBearer()


# ==================== Request/Response Models ====================
class RegisterRequest(BaseModel):
    """User registration request."""
    email: EmailStr
    password: str = Field(..., min_length=12, description="Minimum 12 characters")
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    organization_name: str = Field(..., min_length=2, max_length=255)
    phone: Optional[str] = None


class LoginRequest(BaseModel):
    """Login request."""
    email: EmailStr
    password: str
    mfa_code: Optional[str] = None
    device_name: Optional[str] = None


class LoginResponse(BaseModel):
    """Login response with tokens."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: dict
    mfa_required: bool = False


class RefreshRequest(BaseModel):
    """Token refresh request."""
    refresh_token: str


class MFASetupResponse(BaseModel):
    """MFA setup response."""
    secret: str
    qr_code_uri: str
    backup_codes: list[str]


class MFAVerifyRequest(BaseModel):
    """MFA verification request."""
    code: str


class PasswordChangeRequest(BaseModel):
    """Password change request."""
    current_password: str
    new_password: str = Field(..., min_length=12)


class TokenResponse(BaseModel):
    """Token response."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


# ==================== Dependencies ====================
async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> User:
    """
    Get current authenticated user from JWT token.
    
    Raises HTTPException if token is invalid or user not found.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = token_manager.verify_token(token, token_type="access")
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except Exception:
        raise credentials_exception
    
    # Get user from database
    result = await db.execute(
        select(User).where(User.id == uuid.UUID(user_id))
    )
    user = result.scalar_one_or_none()
    
    if user is None:
        raise credentials_exception
    
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is not active"
        )
    
    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)]
) -> User:
    """Ensure user is active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )
    return current_user


# ==================== Endpoints ====================
@router.post("/register", response_model=dict, status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Register a new user and organization.
    
    Creates:
    - New organization
    - Admin user for the organization
    - Sends verification email
    """
    from app.models.users import Organization
    
    # Check if email already exists
    existing = await db.execute(
        select(User).where(User.email == request.email)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create organization
    org_slug = request.organization_name.lower().replace(" ", "-")[:50]
    organization = Organization(
        name=request.organization_name,
        display_name=request.organization_name,
        slug=f"{org_slug}-{uuid.uuid4().hex[:6]}",
        email=request.email,
        phone=request.phone
    )
    db.add(organization)
    await db.flush()
    
    # Create user
    user = User(
        organization_id=organization.id,
        email=request.email,
        hashed_password=hash_password(request.password),
        first_name=request.first_name,
        last_name=request.last_name,
        phone=request.phone,
        role="firm_admin",
        status=UserStatus.PENDING_VERIFICATION
    )
    db.add(user)
    await db.flush()
    
    # Create audit log
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.USER_CREATED,
        user_id=user.id,
        user_email=user.email,
        organization_id=organization.id,
        details={"registration_type": "self_signup"}
    )
    
    # TODO: Send verification email
    
    return {
        "message": "Registration successful. Please verify your email.",
        "user_id": str(user.id),
        "organization_id": str(organization.id)
    }


@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    req: Request,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """
    Authenticate user and return tokens.
    
    Supports MFA if enabled on user account.
    """
    # Find user
    result = await db.execute(
        select(User).where(User.email == request.email)
    )
    user = result.scalar_one_or_none()
    
    audit = AuditLogger(db)
    
    if not user:
        # Don't reveal if email exists
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Check if account is locked
    if user.locked_until and user.locked_until > datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account locked until {user.locked_until.isoformat()}"
        )
    
    # Verify password
    if not verify_password(request.password, user.hashed_password):
        # Increment failed attempts
        user.failed_login_attempts += 1
        
        if user.failed_login_attempts >= settings.MAX_LOGIN_ATTEMPTS:
            user.locked_until = datetime.now(timezone.utc) + timedelta(
                minutes=settings.LOCKOUT_DURATION_MINUTES
            )
        
        await db.flush()
        
        await audit.log(
            action=AuditAction.LOGIN_FAILED,
            user_id=user.id,
            user_email=user.email,
            ip_address=req.client.host if req.client else None,
            details={"reason": "invalid_password"}
        )
        
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Check MFA
    if user.mfa_enabled:
        if not request.mfa_code:
            return LoginResponse(
                access_token="",
                refresh_token="",
                expires_in=0,
                user={"id": str(user.id), "email": user.email},
                mfa_required=True
            )
        
        if not TOTPManager.verify_totp(user.mfa_secret, request.mfa_code):
            await audit.log(
                action=AuditAction.LOGIN_FAILED,
                user_id=user.id,
                ip_address=req.client.host if req.client else None,
                details={"reason": "invalid_mfa"}
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid MFA code"
            )
    
    # Generate device fingerprint
    device_fingerprint = generate_device_fingerprint(
        req.headers.get("user-agent", ""),
        req.client.host if req.client else "",
    )
    
    # Create tokens
    token_claims = {
        "role": user.role.value if hasattr(user.role, 'value') else user.role,
        "org_id": str(user.organization_id)
    }
    
    access_token, refresh_token = token_manager.create_token_pair(
        subject=str(user.id),
        claims=token_claims,
        device_id=device_fingerprint
    )
    
    # Create session record
    session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_password(refresh_token)[:64],
        device_fingerprint=device_fingerprint,
        device_name=request.device_name,
        ip_address=req.client.host if req.client else "unknown",
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    db.add(session)
    
    # Update user
    user.failed_login_attempts = 0
    user.last_login = datetime.now(timezone.utc)
    
    # Audit log
    await audit.log(
        action=AuditAction.LOGIN_SUCCESS,
        user_id=user.id,
        user_email=user.email,
        organization_id=user.organization_id,
        ip_address=req.client.host if req.client else None,
        user_agent=req.headers.get("user-agent"),
        details={"device_name": request.device_name}
    )
    
    return LoginResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user={
            "id": str(user.id),
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "role": user.role.value if hasattr(user.role, 'value') else user.role,
            "organization_id": str(user.organization_id)
        }
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    request: RefreshRequest,
    req: Request,
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Refresh access token using refresh token."""
    try:
        payload = token_manager.verify_token(request.refresh_token, token_type="refresh")
        user_id = payload.get("sub")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    # Get user
    result = await db.execute(
        select(User).where(User.id == uuid.UUID(user_id))
    )
    user = result.scalar_one_or_none()
    
    if not user or user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )
    
    # Generate new tokens
    token_claims = {
        "role": user.role.value if hasattr(user.role, 'value') else user.role,
        "org_id": str(user.organization_id)
    }
    
    device_fingerprint = generate_device_fingerprint(
        req.headers.get("user-agent", ""),
        req.client.host if req.client else "",
    )
    
    access_token, new_refresh_token = token_manager.create_token_pair(
        subject=str(user.id),
        claims=token_claims,
        device_id=device_fingerprint
    )
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


@router.post("/logout")
async def logout(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Logout current session."""
    # Invalidate all sessions (simple approach)
    # In production, you'd invalidate just the current session
    await db.execute(
        UserSession.__table__.update()
        .where(UserSession.user_id == current_user.id)
        .values(is_active=False)
    )
    
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.LOGOUT,
        user_id=current_user.id,
        user_email=current_user.email
    )
    
    return {"message": "Logged out successfully"}


@router.post("/mfa/setup", response_model=MFASetupResponse)
async def setup_mfa(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Setup MFA for current user."""
    if current_user.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is already enabled"
        )
    
    # Generate secret
    secret = TOTPManager.generate_secret()
    
    # Generate backup codes
    backup_codes = [generate_secure_token(8) for _ in range(10)]
    
    # Store temporarily (user must verify before enabling)
    current_user.mfa_secret = secret
    current_user.backup_codes = backup_codes
    
    # Generate QR code URI
    qr_uri = TOTPManager.get_provisioning_uri(
        secret=secret,
        email=current_user.email,
        issuer="LawGent Enterprise"
    )
    
    return MFASetupResponse(
        secret=secret,
        qr_code_uri=qr_uri,
        backup_codes=backup_codes
    )


@router.post("/mfa/verify")
async def verify_mfa(
    request: MFAVerifyRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Verify MFA code to complete setup."""
    if not current_user.mfa_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA not set up. Call /mfa/setup first."
        )
    
    if not TOTPManager.verify_totp(current_user.mfa_secret, request.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid MFA code"
        )
    
    # Enable MFA
    current_user.mfa_enabled = True
    
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.MFA_ENABLED,
        user_id=current_user.id,
        user_email=current_user.email
    )
    
    return {"message": "MFA enabled successfully"}


@router.post("/password/change")
async def change_password(
    request: PasswordChangeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
):
    """Change current user's password."""
    if not verify_password(request.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )
    
    # Update password
    current_user.hashed_password = hash_password(request.new_password)
    current_user.last_password_change = datetime.now(timezone.utc)
    
    audit = AuditLogger(db)
    await audit.log(
        action=AuditAction.PASSWORD_CHANGED,
        user_id=current_user.id,
        user_email=current_user.email
    )
    
    return {"message": "Password changed successfully"}


@router.get("/me")
async def get_current_user_info(
    current_user: Annotated[User, Depends(get_current_user)]
):
    """Get current user profile."""
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "first_name": current_user.first_name,
        "last_name": current_user.last_name,
        "role": current_user.role.value if hasattr(current_user.role, 'value') else current_user.role,
        "organization_id": str(current_user.organization_id),
        "mfa_enabled": current_user.mfa_enabled,
        "created_at": current_user.created_at.isoformat()
    }
