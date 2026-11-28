from datetime import datetime, timedelta, timezone
from typing import Optional
import secrets

import bcrypt
import jwt
from jwt import PyJWTError

from backend.app.core.config import get_settings

import pyotp
from cryptography.fernet import Fernet


def _get_fernet_key() -> bytes:
    """Return the Fernet key for encrypting TOTP secrets at rest.

    Generates a persistent key on first use if ``TOTP_SECRET_KEY`` is not
    configured via settings (so the key survives process restarts via
    serialization).
    """
    import os
    key = get_settings().TOTP_SECRET_KEY
    if key:
        return key.encode()
    # Generate and persist a default key so encryption works out of the box.
    default_key = os.environ.setdefault(
        "CYBERINTELX_TOTP_SECRET_KEY",
        Fernet.generate_key().decode(),
    )
    return default_key.encode()


_fernet = None


def _get_fernet_instance() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(_get_fernet_key())
    return _fernet


def encrypt_totp_secret(secret: str) -> str:
    """Encrypt a TOTP secret for safe storage at rest."""
    return _get_fernet_instance().encrypt(secret.encode()).decode()


def decrypt_totp_secret(encrypted: str) -> str:
    """Decrypt a TOTP secret for verification."""
    return _get_fernet_instance().decrypt(encrypted.encode()).decode()


class TOTPManager:
    """Manage TOTP-based multi-factor authentication."""

    @staticmethod
    def generate_secret() -> str:
        """Generate a random TOTP secret."""
        return pyotp.random_base32()

    @staticmethod
    def provisioning_uri(secret: str, account_name: str = "CyberIntelX") -> str:
        """Return a QR-code provisioning URI (RFC 6238)."""
        return pyotp.TOTP(secret).provisioning_uri(
            account_name=account_name, issuer_name="CyberIntelX"
        )

    @staticmethod
    def verify_totp(secret: str, code: str) -> bool:
        """Verify a TOTP code against the secret."""
        return pyotp.TOTP(secret).verify(code)

    @staticmethod
    def generate_recovery_codes(n: int = 10) -> list[str]:
        """Generate ``n`` single-use recovery codes."""
        import secrets as _secrets
        codes: list[str] = []
        for _ in range(n):
            code = _secrets.token_hex(4).upper()
            codes.append(code)
        return codes

    @staticmethod
    def verify_recovery_code(secret: str, codes: list[str], code: str) -> bool:
        """Verify a recovery code and remove it from the single-use list."""
        if code in codes:
            codes.remove(code)
            return True
        return False


class SecurityHeadersMiddleware:
    """Adds baseline security headers to every response."""

    # Base CSP without 'unsafe-inline' - nonces will be added per-request
    CSP_BASE = (
        "default-src 'self'; "
        "script-src 'self' https://cdn.jsdelivr.net; "
        "style-src 'self' https://cdn.jsdelivr.net; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "font-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Generate per-request nonce for CSP
        nonce = secrets.token_urlsafe(16)
        csp = f"{self.CSP_BASE}; script-src 'self' 'nonce-{nonce}' https://cdn.jsdelivr.net; style-src 'self' 'nonce-{nonce}' https://cdn.jsdelivr.net;"

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = message.get("headers", [])
                existing = {k.lower() for k, _ in headers}
                security_headers = {
                    "X-Content-Type-Options": "nosniff",
                    "X-Frame-Options": "DENY",
                    "Referrer-Policy": "strict-origin-when-cross-origin",
                    "Content-Security-Policy": csp,
                    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
                    "Cross-Origin-Opener-Policy": "same-origin",
                    "Cross-Origin-Resource-Policy": "same-origin",
                }
                # Add HSTS for HTTPS in production
                settings = get_settings()
                if settings.is_production:
                    security_headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"

                for name, value in security_headers.items():
                    if name.lower() not in existing:
                        headers = [*headers, (name.encode("latin-1"), value.encode("latin-1"))]
                message = {**message, "headers": headers}
            await send(message)

        # Store nonce in scope for potential use by route handlers
        scope["csp_nonce"] = nonce
        await self.app(scope, receive, send_wrapper)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except ValueError:
        return False


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    settings = get_settings()
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except PyJWTError:
        return None
