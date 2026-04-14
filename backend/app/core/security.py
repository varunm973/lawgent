"""
Enterprise Security Module
==========================

Military-grade security implementation for legal data protection.
Compliant with: ISO 27001, SOC 2 Type II, DPDP Act 2023.
"""

import hashlib
import hmac
import secrets
import struct
import time
from base64 import b64decode, b64encode
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Tuple

from cryptography.fernet import Fernet
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings


# ==================== Password Hashing ====================
# Using Argon2 (winner of Password Hashing Competition) with bcrypt fallback
pwd_context = CryptContext(
    schemes=["argon2", "bcrypt"],
    default="argon2",
    argon2__memory_cost=65536,  # 64MB
    argon2__time_cost=3,
    argon2__parallelism=4,
    deprecated="auto"
)


def hash_password(password: str) -> str:
    """
    Hash password using Argon2id.
    
    Args:
        password: Plain text password
        
    Returns:
        Hashed password string
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify password against hash.
    
    Uses constant-time comparison to prevent timing attacks.
    """
    return pwd_context.verify(plain_password, hashed_password)


def needs_rehash(hashed_password: str) -> bool:
    """Check if password needs rehashing (algorithm upgrade)."""
    return pwd_context.needs_update(hashed_password)


# ==================== AES-256 Encryption ====================
class AES256Encryption:
    """
    AES-256-GCM encryption for document content.
    
    Features:
    - Authenticated encryption (integrity + confidentiality)
    - Unique nonce per encryption
    - Key derivation from master key
    """
    
    NONCE_SIZE = 12  # 96 bits for GCM
    TAG_SIZE = 16    # 128 bits authentication tag
    SALT_SIZE = 32   # 256 bits salt
    
    def __init__(self, master_key: Optional[str] = None):
        """Initialize with master encryption key."""
        self.master_key = (
            master_key or 
            settings.ENCRYPTION_KEY.get_secret_value()
        ).encode()
    
    def _derive_key(self, salt: bytes) -> bytes:
        """Derive encryption key from master key using PBKDF2."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,  # 256 bits
            salt=salt,
            iterations=100000,  # OWASP recommended minimum
            backend=default_backend()
        )
        return kdf.derive(self.master_key)
    
    def encrypt(self, plaintext: str | bytes) -> str:
        """
        Encrypt data using AES-256-GCM.
        
        Args:
            plaintext: Data to encrypt
            
        Returns:
            Base64 encoded ciphertext with salt, nonce, and tag
        """
        if isinstance(plaintext, str):
            plaintext = plaintext.encode('utf-8')
        
        # Generate unique salt and nonce
        salt = secrets.token_bytes(self.SALT_SIZE)
        nonce = secrets.token_bytes(self.NONCE_SIZE)
        
        # Derive key
        key = self._derive_key(salt)
        
        # Encrypt with AES-256-GCM
        cipher = Cipher(
            algorithms.AES(key),
            modes.GCM(nonce),
            backend=default_backend()
        )
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(plaintext) + encryptor.finalize()
        
        # Combine: salt + nonce + tag + ciphertext
        encrypted = salt + nonce + encryptor.tag + ciphertext
        
        return b64encode(encrypted).decode('utf-8')
    
    def decrypt(self, encrypted_data: str) -> str:
        """
        Decrypt AES-256-GCM encrypted data.
        
        Args:
            encrypted_data: Base64 encoded encrypted string
            
        Returns:
            Decrypted plaintext string
            
        Raises:
            ValueError: If decryption fails (tampered data)
        """
        try:
            encrypted = b64decode(encrypted_data)
            
            # Extract components
            salt = encrypted[:self.SALT_SIZE]
            nonce = encrypted[self.SALT_SIZE:self.SALT_SIZE + self.NONCE_SIZE]
            tag = encrypted[self.SALT_SIZE + self.NONCE_SIZE:
                          self.SALT_SIZE + self.NONCE_SIZE + self.TAG_SIZE]
            ciphertext = encrypted[self.SALT_SIZE + self.NONCE_SIZE + self.TAG_SIZE:]
            
            # Derive key
            key = self._derive_key(salt)
            
            # Decrypt
            cipher = Cipher(
                algorithms.AES(key),
                modes.GCM(nonce, tag),
                backend=default_backend()
            )
            decryptor = cipher.decryptor()
            plaintext = decryptor.update(ciphertext) + decryptor.finalize()
            
            return plaintext.decode('utf-8')
            
        except Exception as e:
            raise ValueError(f"Decryption failed - data may be tampered: {e}")


# Global encryption instance
encryption = AES256Encryption()


# ==================== JWT Token Management ====================
class TokenManager:
    """
    JWT token management with refresh token rotation.
    
    Features:
    - Short-lived access tokens (15 min default)
    - Refresh token rotation
    - Token blacklisting support
    - Device binding
    """
    
    def __init__(self):
        self.secret_key = settings.JWT_SECRET_KEY.get_secret_value()
        self.algorithm = settings.JWT_ALGORITHM
        self.access_expire = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        self.refresh_expire = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    
    def create_access_token(
        self,
        subject: str,
        additional_claims: dict[str, Any] | None = None,
        expires_delta: timedelta | None = None
    ) -> str:
        """
        Create JWT access token.
        
        Args:
            subject: User ID or identifier
            additional_claims: Extra claims (role, permissions, etc.)
            expires_delta: Custom expiration time
            
        Returns:
            Encoded JWT token
        """
        now = datetime.now(timezone.utc)
        expire = now + (expires_delta or self.access_expire)
        
        claims = {
            "sub": str(subject),
            "iat": now,
            "exp": expire,
            "type": "access",
            "jti": secrets.token_urlsafe(32)  # Unique token ID
        }
        
        if additional_claims:
            claims.update(additional_claims)
        
        return jwt.encode(claims, self.secret_key, algorithm=self.algorithm)
    
    def create_refresh_token(
        self,
        subject: str,
        device_id: str | None = None
    ) -> str:
        """
        Create refresh token with device binding.
        
        Args:
            subject: User ID
            device_id: Device fingerprint for binding
            
        Returns:
            Encoded refresh token
        """
        now = datetime.now(timezone.utc)
        expire = now + self.refresh_expire
        
        claims = {
            "sub": str(subject),
            "iat": now,
            "exp": expire,
            "type": "refresh",
            "jti": secrets.token_urlsafe(32),
            "device_id": device_id
        }
        
        return jwt.encode(claims, self.secret_key, algorithm=self.algorithm)
    
    def verify_token(
        self,
        token: str,
        token_type: str = "access"
    ) -> dict[str, Any]:
        """
        Verify and decode JWT token.
        
        Args:
            token: JWT token string
            token_type: Expected token type (access/refresh)
            
        Returns:
            Decoded token claims
            
        Raises:
            JWTError: If token is invalid or expired
        """
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm]
            )
            
            if payload.get("type") != token_type:
                raise JWTError(f"Invalid token type: expected {token_type}")
            
            return payload
            
        except jwt.ExpiredSignatureError:
            raise JWTError("Token has expired")
        except jwt.JWTClaimsError as e:
            raise JWTError(f"Invalid claims: {e}")
        except Exception as e:
            raise JWTError(f"Token validation failed: {e}")
    
    def create_token_pair(
        self,
        subject: str,
        claims: dict[str, Any] | None = None,
        device_id: str | None = None
    ) -> Tuple[str, str]:
        """
        Create access and refresh token pair.
        
        Returns:
            Tuple of (access_token, refresh_token)
        """
        access_token = self.create_access_token(subject, claims)
        refresh_token = self.create_refresh_token(subject, device_id)
        return access_token, refresh_token


# Global token manager
token_manager = TokenManager()


# ==================== TOTP (Time-based One-Time Password) ====================
class TOTPManager:
    """
    TOTP implementation for MFA.
    
    Compatible with Google Authenticator, Authy, etc.
    """
    
    DIGITS = 6
    PERIOD = 30  # seconds
    ALGORITHM = "sha1"
    
    @staticmethod
    def generate_secret() -> str:
        """Generate new TOTP secret key."""
        return b64encode(secrets.token_bytes(20)).decode('utf-8')
    
    @staticmethod
    def _generate_hotp(secret: bytes, counter: int) -> str:
        """Generate HOTP value."""
        counter_bytes = struct.pack('>Q', counter)
        
        hmac_hash = hmac.new(secret, counter_bytes, hashlib.sha1).digest()
        
        offset = hmac_hash[-1] & 0x0F
        code = struct.unpack('>I', hmac_hash[offset:offset + 4])[0]
        code = (code & 0x7FFFFFFF) % (10 ** TOTPManager.DIGITS)
        
        return str(code).zfill(TOTPManager.DIGITS)
    
    @classmethod
    def generate_totp(cls, secret: str) -> str:
        """Generate current TOTP code."""
        secret_bytes = b64decode(secret)
        counter = int(time.time()) // cls.PERIOD
        return cls._generate_hotp(secret_bytes, counter)
    
    @classmethod
    def verify_totp(cls, secret: str, code: str, window: int = 1) -> bool:
        """
        Verify TOTP code with time window tolerance.
        
        Args:
            secret: TOTP secret key
            code: Code to verify
            window: Number of periods to check before/after
            
        Returns:
            True if code is valid
        """
        secret_bytes = b64decode(secret)
        current_counter = int(time.time()) // cls.PERIOD
        
        for offset in range(-window, window + 1):
            expected = cls._generate_hotp(secret_bytes, current_counter + offset)
            if hmac.compare_digest(expected, code):
                return True
        
        return False
    
    @classmethod
    def get_provisioning_uri(
        cls,
        secret: str,
        email: str,
        issuer: str = "LawGent Enterprise"
    ) -> str:
        """
        Generate provisioning URI for QR code.
        
        Args:
            secret: TOTP secret
            email: User email
            issuer: Application name
            
        Returns:
            otpauth:// URI for QR code
        """
        from urllib.parse import quote
        
        secret_b32 = b64encode(b64decode(secret)).decode().replace('=', '')
        
        return (
            f"otpauth://totp/{quote(issuer)}:{quote(email)}"
            f"?secret={secret_b32}&issuer={quote(issuer)}"
            f"&algorithm={cls.ALGORITHM.upper()}&digits={cls.DIGITS}"
            f"&period={cls.PERIOD}"
        )


# ==================== API Key Management ====================
class APIKeyManager:
    """
    Secure API key generation and validation.
    
    Features:
    - Cryptographically secure generation
    - Hashed storage
    - Rate limit tracking
    """
    
    PREFIX = "lgnt"  # LawGent prefix
    KEY_LENGTH = 32  # 256 bits of entropy
    
    @classmethod
    def generate_api_key(cls) -> Tuple[str, str]:
        """
        Generate new API key.
        
        Returns:
            Tuple of (full_key, hashed_key)
            full_key shown once to user, hashed_key stored
        """
        random_bytes = secrets.token_bytes(cls.KEY_LENGTH)
        key_body = b64encode(random_bytes).decode('utf-8').rstrip('=')
        
        full_key = f"{cls.PREFIX}_{key_body}"
        hashed_key = cls.hash_api_key(full_key)
        
        return full_key, hashed_key
    
    @staticmethod
    def hash_api_key(api_key: str) -> str:
        """Hash API key for secure storage."""
        return hashlib.sha256(api_key.encode()).hexdigest()
    
    @classmethod
    def validate_format(cls, api_key: str) -> bool:
        """Validate API key format."""
        if not api_key or not api_key.startswith(f"{cls.PREFIX}_"):
            return False
        return len(api_key) > len(cls.PREFIX) + 10


# ==================== Device Fingerprinting ====================
def generate_device_fingerprint(
    user_agent: str,
    ip_address: str,
    additional_data: str = ""
) -> str:
    """
    Generate device fingerprint for session binding.
    
    Args:
        user_agent: Browser user agent
        ip_address: Client IP
        additional_data: Additional identifying info
        
    Returns:
        SHA-256 fingerprint hash
    """
    fingerprint_data = f"{user_agent}|{ip_address}|{additional_data}"
    return hashlib.sha256(fingerprint_data.encode()).hexdigest()


# ==================== Secure Random Utilities ====================
def generate_secure_token(length: int = 32) -> str:
    """Generate cryptographically secure random token."""
    return secrets.token_urlsafe(length)


def generate_verification_code(length: int = 6) -> str:
    """Generate numeric verification code."""
    return ''.join(secrets.choice('0123456789') for _ in range(length))
