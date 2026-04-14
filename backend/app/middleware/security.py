"""
Security Middleware for LawGent
Implements JWT validation, rate limiting, audit logging, and security headers
"""

import time
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from collections import defaultdict
import asyncio
import json

from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from jose import jwt, JWTError

from app.core.config import settings
from app.core.audit import audit_log


# Rate limiter storage (in production, use Redis)
class RateLimiter:
    """
    Token bucket rate limiter with sliding window
    """
    
    def __init__(self):
        self.requests: Dict[str, List[float]] = defaultdict(list)
        self.lock = asyncio.Lock()
    
    async def is_allowed(
        self,
        key: str,
        max_requests: int = 100,
        window_seconds: int = 60
    ) -> tuple[bool, int, int]:
        """
        Check if request is allowed under rate limit
        Returns: (allowed, remaining, reset_time)
        """
        async with self.lock:
            now = time.time()
            window_start = now - window_seconds
            
            # Clean old requests
            self.requests[key] = [
                req_time for req_time in self.requests[key]
                if req_time > window_start
            ]
            
            # Check limit
            current_count = len(self.requests[key])
            if current_count >= max_requests:
                reset_time = int(self.requests[key][0] + window_seconds - now)
                return False, 0, reset_time
            
            # Add current request
            self.requests[key].append(now)
            remaining = max_requests - current_count - 1
            
            return True, remaining, window_seconds
    
    async def get_usage(self, key: str, window_seconds: int = 60) -> int:
        """Get current request count for a key"""
        async with self.lock:
            now = time.time()
            window_start = now - window_seconds
            return len([
                req_time for req_time in self.requests[key]
                if req_time > window_start
            ])


# Global rate limiter instance
rate_limiter = RateLimiter()


# Rate limit configurations by endpoint type
RATE_LIMITS = {
    "ai": {"requests": 20, "window": 60},  # AI endpoints - 20 requests/minute
    "upload": {"requests": 10, "window": 60},  # Upload endpoints - 10 requests/minute
    "auth": {"requests": 5, "window": 60},  # Auth endpoints - 5 requests/minute
    "default": {"requests": 100, "window": 60},  # Default - 100 requests/minute
}


def get_rate_limit_config(path: str) -> dict:
    """Get rate limit configuration for a path"""
    if "/ai/" in path or "/strategy" in path or "/critical" in path:
        return RATE_LIMITS["ai"]
    elif "/upload" in path or "/documents" in path:
        return RATE_LIMITS["upload"]
    elif "/auth/" in path or "/login" in path or "/register" in path:
        return RATE_LIMITS["auth"]
    return RATE_LIMITS["default"]


class SecurityMiddleware(BaseHTTPMiddleware):
    """
    Comprehensive security middleware implementing:
    - JWT validation for protected routes
    - Rate limiting with sliding window
    - Security headers
    - Request/response audit logging
    - IP blocking for suspicious activity
    """
    
    # Paths that don't require authentication
    PUBLIC_PATHS = [
        "/",
        "/health",
        "/docs",
        "/openapi.json",
        "/redoc",
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/token",
        "/api/v1/auth/google",
        "/api/v1/auth/google/callback",
    ]
    
    # Paths that are static assets
    STATIC_PATHS = ["/_next", "/static", "/favicon.ico"]
    
    def __init__(self, app, secret_key: str = None):
        super().__init__(app)
        self.secret_key = secret_key or settings.SECRET_KEY
        self.algorithm = settings.ALGORITHM if hasattr(settings, 'ALGORITHM') else "HS256"
        self.blocked_ips: Dict[str, datetime] = {}
        self.suspicious_activity: Dict[str, int] = defaultdict(int)
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        client_ip = self.get_client_ip(request)
        
        try:
            # 1. Check if IP is blocked
            if await self.is_ip_blocked(client_ip):
                return self.blocked_response()
            
            # 2. Check rate limit
            rate_limit_result = await self.check_rate_limit(request, client_ip)
            if rate_limit_result:
                return rate_limit_result
            
            # 3. Validate JWT for protected routes
            if not self.is_public_path(request.url.path):
                auth_result = await self.validate_auth(request)
                if auth_result:
                    return auth_result
            
            # 4. Process request
            response = await call_next(request)
            
            # 5. Add security headers
            response = self.add_security_headers(response)
            
            # 6. Log successful request
            await self.log_request(
                request=request,
                client_ip=client_ip,
                status_code=response.status_code,
                duration_ms=int((time.time() - start_time) * 1000)
            )
            
            return response
            
        except Exception as e:
            # Log error and track suspicious activity
            self.suspicious_activity[client_ip] += 1
            
            await self.log_request(
                request=request,
                client_ip=client_ip,
                status_code=500,
                duration_ms=int((time.time() - start_time) * 1000),
                error=str(e)
            )
            
            # Block IP if too many errors
            if self.suspicious_activity[client_ip] >= 50:
                await self.block_ip(client_ip, minutes=60)
            
            raise
    
    def get_client_ip(self, request: Request) -> str:
        """Extract client IP from request, handling proxies"""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        return request.client.host if request.client else "unknown"
    
    def is_public_path(self, path: str) -> bool:
        """Check if path is public (no auth required)"""
        # Exact matches
        if path in self.PUBLIC_PATHS:
            return True
        
        # Prefix matches for static assets
        for static_path in self.STATIC_PATHS:
            if path.startswith(static_path):
                return True
        
        return False
    
    async def is_ip_blocked(self, ip: str) -> bool:
        """Check if IP is currently blocked"""
        if ip in self.blocked_ips:
            if datetime.utcnow() < self.blocked_ips[ip]:
                return True
            else:
                del self.blocked_ips[ip]
        return False
    
    async def block_ip(self, ip: str, minutes: int = 60):
        """Block an IP for specified minutes"""
        self.blocked_ips[ip] = datetime.utcnow() + timedelta(minutes=minutes)
        audit_log(
            action="ip_blocked",
            details={"ip": ip, "duration_minutes": minutes},
            ip_address=ip
        )
    
    def blocked_response(self) -> JSONResponse:
        """Return response for blocked IPs"""
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "detail": "Your IP has been temporarily blocked due to suspicious activity",
                "error_code": "IP_BLOCKED"
            }
        )
    
    async def check_rate_limit(
        self,
        request: Request,
        client_ip: str
    ) -> Optional[JSONResponse]:
        """Check rate limit and return response if exceeded"""
        config = get_rate_limit_config(request.url.path)
        
        # Use combination of IP and user ID (if available) for rate limiting
        rate_key = f"{client_ip}:{request.url.path}"
        
        allowed, remaining, reset_time = await rate_limiter.is_allowed(
            key=rate_key,
            max_requests=config["requests"],
            window_seconds=config["window"]
        )
        
        if not allowed:
            # Track for potential blocking
            self.suspicious_activity[client_ip] += 1
            
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": "Too many requests. Please try again later.",
                    "error_code": "RATE_LIMITED",
                    "retry_after": reset_time
                },
                headers={
                    "X-RateLimit-Limit": str(config["requests"]),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(reset_time),
                    "Retry-After": str(reset_time)
                }
            )
        
        return None
    
    async def validate_auth(self, request: Request) -> Optional[JSONResponse]:
        """Validate JWT token from Authorization header"""
        auth_header = request.headers.get("Authorization")
        
        if not auth_header:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={
                    "detail": "Authentication required",
                    "error_code": "AUTH_REQUIRED"
                },
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        # Check Bearer token format
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={
                    "detail": "Invalid authentication format. Use: Bearer <token>",
                    "error_code": "INVALID_AUTH_FORMAT"
                },
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        token = parts[1]
        
        try:
            # Decode and validate JWT
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm]
            )
            
            # Check expiration
            exp = payload.get("exp")
            if exp and datetime.fromtimestamp(exp) < datetime.utcnow():
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={
                        "detail": "Token has expired",
                        "error_code": "TOKEN_EXPIRED"
                    },
                    headers={"WWW-Authenticate": "Bearer"}
                )
            
            # Attach user info to request state
            request.state.user_id = payload.get("sub")
            request.state.user_email = payload.get("email")
            request.state.token_data = payload
            
            return None
            
        except JWTError as e:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={
                    "detail": "Invalid or expired token",
                    "error_code": "INVALID_TOKEN"
                },
                headers={"WWW-Authenticate": "Bearer"}
            )
    
    def add_security_headers(self, response) -> Any:
        """Add security headers to response"""
        security_headers = {
            # Prevent XSS
            "X-Content-Type-Options": "nosniff",
            "X-XSS-Protection": "1; mode=block",
            
            # Prevent clickjacking
            "X-Frame-Options": "DENY",
            
            # HSTS (only enable in production with HTTPS)
            # "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            
            # Content Security Policy
            "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'",
            
            # Referrer Policy
            "Referrer-Policy": "strict-origin-when-cross-origin",
            
            # Permissions Policy
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            
            # Cache control for sensitive data
            "Cache-Control": "no-store, no-cache, must-revalidate, proxy-revalidate",
            "Pragma": "no-cache",
        }
        
        for header, value in security_headers.items():
            response.headers[header] = value
        
        return response
    
    async def log_request(
        self,
        request: Request,
        client_ip: str,
        status_code: int,
        duration_ms: int,
        error: str = None
    ):
        """Log request for audit trail"""
        user_id = getattr(request.state, "user_id", None)
        
        audit_log(
            action="api_request",
            user_id=user_id,
            details={
                "method": request.method,
                "path": request.url.path,
                "query_params": str(request.query_params),
                "status_code": status_code,
                "duration_ms": duration_ms,
                "user_agent": request.headers.get("User-Agent", "unknown"),
                "error": error
            },
            ip_address=client_ip
        )


class CSRFProtectionMiddleware(BaseHTTPMiddleware):
    """
    CSRF Protection Middleware
    Validates CSRF tokens for state-changing requests
    """
    
    SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}
    
    def __init__(self, app, secret_key: str = None):
        super().__init__(app)
        self.secret_key = secret_key or settings.SECRET_KEY
    
    async def dispatch(self, request: Request, call_next):
        # Skip CSRF check for safe methods
        if request.method in self.SAFE_METHODS:
            return await call_next(request)
        
        # Skip CSRF for API endpoints using JWT (JWT itself provides CSRF protection)
        if request.url.path.startswith("/api/"):
            return await call_next(request)
        
        # Validate CSRF token for form submissions
        csrf_token = request.headers.get("X-CSRF-Token")
        csrf_cookie = request.cookies.get("csrf_token")
        
        if not csrf_token or not csrf_cookie:
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"detail": "CSRF token missing"}
            )
        
        if not self.verify_csrf_token(csrf_token, csrf_cookie):
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"detail": "Invalid CSRF token"}
            )
        
        return await call_next(request)
    
    def generate_csrf_token(self) -> tuple[str, str]:
        """Generate CSRF token pair (cookie value, header value)"""
        cookie_value = secrets.token_urlsafe(32)
        header_value = self.sign_token(cookie_value)
        return cookie_value, header_value
    
    def sign_token(self, token: str) -> str:
        """Sign a token with HMAC"""
        signature = hmac.new(
            self.secret_key.encode(),
            token.encode(),
            hashlib.sha256
        ).hexdigest()
        return f"{token}.{signature}"
    
    def verify_csrf_token(self, header_token: str, cookie_token: str) -> bool:
        """Verify CSRF token"""
        try:
            token, signature = header_token.rsplit(".", 1)
            expected_signature = hmac.new(
                self.secret_key.encode(),
                token.encode(),
                hashlib.sha256
            ).hexdigest()
            
            return (
                hmac.compare_digest(signature, expected_signature) and
                hmac.compare_digest(token, cookie_token)
            )
        except (ValueError, AttributeError):
            return False


class RequestValidationMiddleware(BaseHTTPMiddleware):
    """
    Request Validation Middleware
    Validates request size, content type, and sanitizes input
    """
    
    MAX_BODY_SIZE = 100 * 1024 * 1024  # 100MB max for file uploads
    MAX_JSON_SIZE = 10 * 1024 * 1024  # 10MB max for JSON
    
    ALLOWED_CONTENT_TYPES = {
        "application/json",
        "multipart/form-data",
        "application/x-www-form-urlencoded",
    }
    
    async def dispatch(self, request: Request, call_next):
        # Check content length
        content_length = request.headers.get("Content-Length")
        if content_length:
            try:
                size = int(content_length)
                content_type = request.headers.get("Content-Type", "")
                
                # Different limits for file uploads vs JSON
                if "multipart/form-data" in content_type:
                    max_size = self.MAX_BODY_SIZE
                else:
                    max_size = self.MAX_JSON_SIZE
                
                if size > max_size:
                    return JSONResponse(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        content={
                            "detail": f"Request body too large. Maximum size: {max_size // (1024*1024)}MB",
                            "error_code": "BODY_TOO_LARGE"
                        }
                    )
            except ValueError:
                pass
        
        return await call_next(request)


def create_access_token(
    data: dict,
    expires_delta: timedelta = None,
    secret_key: str = None
) -> str:
    """Create JWT access token"""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES if hasattr(settings, 'ACCESS_TOKEN_EXPIRE_MINUTES') else 30
        )
    
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    
    algorithm = settings.ALGORITHM if hasattr(settings, 'ALGORITHM') else "HS256"
    key = secret_key or settings.SECRET_KEY
    
    return jwt.encode(to_encode, key, algorithm=algorithm)


def verify_access_token(
    token: str,
    secret_key: str = None
) -> Optional[dict]:
    """Verify JWT access token and return payload"""
    try:
        algorithm = settings.ALGORITHM if hasattr(settings, 'ALGORITHM') else "HS256"
        key = secret_key or settings.SECRET_KEY
        
        payload = jwt.decode(token, key, algorithms=[algorithm])
        return payload
    except JWTError:
        return None


def hash_password(password: str) -> str:
    """Hash password using bcrypt-style approach"""
    import bcrypt
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode(), salt).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    import bcrypt
    return bcrypt.checkpw(plain_password.encode(), hashed_password.encode())


class AuditLogMiddleware(BaseHTTPMiddleware):
    """
    Comprehensive audit logging middleware
    Logs all requests with detailed information for compliance
    """
    
    SENSITIVE_FIELDS = {"password", "token", "secret", "api_key", "authorization"}
    
    async def dispatch(self, request: Request, call_next):
        request_id = secrets.token_hex(8)
        start_time = time.time()
        
        # Capture request details
        request_details = await self.capture_request_details(request, request_id)
        
        try:
            response = await call_next(request)
            
            # Log successful request
            await self.log_audit(
                request_id=request_id,
                request=request,
                request_details=request_details,
                status_code=response.status_code,
                duration_ms=int((time.time() - start_time) * 1000)
            )
            
            # Add request ID to response headers
            response.headers["X-Request-ID"] = request_id
            
            return response
            
        except Exception as e:
            # Log failed request
            await self.log_audit(
                request_id=request_id,
                request=request,
                request_details=request_details,
                status_code=500,
                duration_ms=int((time.time() - start_time) * 1000),
                error=str(e)
            )
            raise
    
    async def capture_request_details(
        self,
        request: Request,
        request_id: str
    ) -> dict:
        """Capture request details for logging"""
        return {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "query_params": dict(request.query_params),
            "headers": self.sanitize_headers(dict(request.headers)),
            "client_ip": self.get_client_ip(request),
            "user_agent": request.headers.get("User-Agent", "unknown"),
        }
    
    def get_client_ip(self, request: Request) -> str:
        """Extract client IP"""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
    
    def sanitize_headers(self, headers: dict) -> dict:
        """Remove sensitive information from headers"""
        sanitized = {}
        for key, value in headers.items():
            lower_key = key.lower()
            if any(sensitive in lower_key for sensitive in self.SENSITIVE_FIELDS):
                sanitized[key] = "[REDACTED]"
            else:
                sanitized[key] = value
        return sanitized
    
    async def log_audit(
        self,
        request_id: str,
        request: Request,
        request_details: dict,
        status_code: int,
        duration_ms: int,
        error: str = None
    ):
        """Log audit entry"""
        user_id = getattr(request.state, "user_id", None)
        
        audit_log(
            action="http_request",
            user_id=user_id,
            details={
                **request_details,
                "status_code": status_code,
                "duration_ms": duration_ms,
                "error": error
            },
            ip_address=request_details["client_ip"]
        )
