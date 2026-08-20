import hashlib
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.request_id import get_request_id
from backend.app.core.security import create_access_token, get_password_hash, verify_password
from backend.app.core.totp import generate_totp_secret, provisioning_uri, verify_totp
from backend.app.db.models.auth_security import Credential, LoginHistory, MfaSecret, SecurityEvent
from backend.app.db.models.users import RefreshToken, User
from backend.app.models.enums import UserRole

logger = logging.getLogger(__name__)


class AuthError(Exception):
    pass


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    # ------------------------------------------------------------------ users

    async def get_user_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.email == email.lower()))
        return result.scalar_one_or_none()

    # ------------------------------------------------------------- authentication

    async def authenticate(
        self,
        email: str,
        password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> dict:
        """Full login attempt with lockout, history, and MFA detection.

        Returns {"user": User|None, "status": str, "mfa_required": bool}.
        status is one of: ok, bad_password, locked, disabled, unknown_user.
        """
        user = await self.get_user_by_email(email)
        if not user:
            await self._record_login_history(None, email, False, "unknown_user", ip_address, user_agent)
            return {"user": None, "status": "unknown_user", "mfa_required": False}

        cred = await self._get_credentials(user.id)

        now = datetime.now(timezone.utc)
        locked_until = cred.locked_until
        if locked_until is not None and locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until is not None and locked_until > now:
            await self._record_login_history(user, email, False, "locked", ip_address, user_agent)
            return {"user": None, "status": "locked", "mfa_required": False}

        if not user.is_active:
            await self._record_login_history(user, email, False, "disabled", ip_address, user_agent)
            return {"user": None, "status": "disabled", "mfa_required": False}

        if not verify_password(password, cred.password_hash):
            cred.failed_login_count += 1
            if cred.failed_login_count >= self.settings.LOGIN_MAX_ATTEMPTS:
                cred.lockout_count += 1
                minutes = self._lockout_minutes(cred.lockout_count)
                cred.locked_until = now + timedelta(minutes=minutes)
                cred.failed_login_count = 0
                await self._record_security_event(
                    "account_locked",
                    user.id,
                    "warning",
                    {
                        "max_attempts": self.settings.LOGIN_MAX_ATTEMPTS,
                        "lockout_minutes": minutes,
                    },
                    ip_address,
                    user_agent,
                )
                await self._record_login_history(user, email, False, "locked", ip_address, user_agent)
            else:
                await self._record_login_history(user, email, False, "bad_password", ip_address, user_agent)
            return {"user": None, "status": "bad_password", "mfa_required": False}

        cred.failed_login_count = 0
        cred.lockout_count = 0
        cred.locked_until = None
        await self._record_login_history(user, email, True, "ok", ip_address, user_agent)

        mfa = await self._get_mfa(user.id)
        return {
            "user": user,
            "status": "ok",
            "mfa_required": bool(mfa and mfa.enabled),
        }

    def _lockout_minutes(self, lockout_count: int) -> int:
        multiplier = min(3 ** (lockout_count - 1), 12)
        return min(
            self.settings.LOGIN_LOCKOUT_BASE_MINUTES * multiplier,
            self.settings.LOGIN_LOCKOUT_MAX_MINUTES,
        )

    # ------------------------------------------------------------------- tokens

    async def create_token_pair(
        self,
        user: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> dict:
        access_token = create_access_token(
            {
                "sub": str(user.id),
                "role": user.role.value,
                "email": user.email,
                "ver": user.token_version,
            }
        )
        raw_refresh, _ = await self._issue_refresh_token(
            user, ip_address=ip_address, user_agent=user_agent
        )

        return {
            "access_token": access_token,
            "refresh_token": raw_refresh,
            "token_type": "bearer",
            "expires_in": self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }

    def create_mfa_token(self, user: User) -> str:
        return create_access_token(
            {"sub": str(user.id), "scope": "mfa"},
            expires_delta=timedelta(minutes=self.settings.MFA_TOKEN_EXPIRE_MINUTES),
        )

    async def refresh(
        self,
        refresh_token: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> dict:
        result = await self.db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == self._hash_token(refresh_token))
        )
        token = result.scalar_one_or_none()

        if not token:
            raise AuthError("Invalid or expired refresh token")

        if not token.is_valid:
            if token.revoked_at is not None:
                await self._record_security_event(
                    "refresh_reuse",
                    token.user_id,
                    "critical",
                    {"token_id": str(token.id)},
                    ip_address,
                    user_agent,
                )
            raise AuthError("Invalid or expired refresh token")

        user = await self.get_user_by_id(token.user_id)
        if not user or not user.is_active:
            raise AuthError("User is inactive")

        raw_new_refresh, new_token = await self._issue_refresh_token(
            user, ip_address=ip_address, user_agent=user_agent
        )

        token.revoked_at = datetime.now(timezone.utc)
        token.replaced_by = new_token.id

        return {
            "access_token": create_access_token(
                {
                    "sub": str(user.id),
                    "role": user.role.value,
                    "email": user.email,
                    "ver": user.token_version,
                }
            ),
            "refresh_token": raw_new_refresh,
            "token_type": "bearer",
            "expires_in": self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }

    async def logout(self, refresh_token: str) -> None:
        result = await self.db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == self._hash_token(refresh_token))
        )
        token = result.scalar_one_or_none()
        if token and not token.revoked_at:
            token.revoked_at = datetime.now(timezone.utc)

    # ------------------------------------------------------------------ user CRUD

    async def create_user(
        self,
        email: str,
        full_name: str,
        password: str,
        role: UserRole,
        designation: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> User:
        if len(password) < 12:
            raise AuthError("Password must be at least 12 characters")
        if await self.get_user_by_email(email):
            raise AuthError("User with this email already exists")

        password_hash = get_password_hash(password)
        user = User(
            email=email.lower(),
            full_name=full_name,
            role=role,
            is_active=True,
            password_hash=password_hash,
            designation=designation,
            phone=phone,
        )
        self.db.add(user)
        await self.db.flush()
        self.db.add(
            Credential(
                user_id=user.id,
                password_hash=password_hash,
                password_changed_at=datetime.now(timezone.utc),
            )
        )
        await self.db.flush()
        return user

    async def list_users(
        self,
        role: Optional[UserRole] = None,
        active_only: bool = False,
    ) -> list[User]:
        query = select(User)
        if role is not None:
            query = query.where(User.role == role)
        if active_only:
            query = query.where(User.is_active == True)
        query = query.order_by(User.created_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def update_user(
        self,
        user_id: uuid.UUID,
        full_name: Optional[str] = None,
        role: Optional[UserRole] = None,
        is_active: Optional[bool] = None,
        designation: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> User:
        user = await self.get_user_by_id(user_id)
        if not user:
            raise AuthError("User not found")

        if full_name is not None:
            user.full_name = full_name
        if role is not None and role != user.role:
            user.role = role
            user.token_version += 1
        if is_active is not None and is_active != user.is_active:
            user.is_active = is_active
            user.token_version += 1
        if designation is not None:
            user.designation = designation
        if phone is not None:
            user.phone = phone
        user.updated_at = datetime.now(timezone.utc)
        return user

    async def reset_password(self, user_id: uuid.UUID, new_password: str) -> User:
        if len(new_password) < 12:
            raise AuthError("Password must be at least 12 characters")
        user = await self.get_user_by_id(user_id)
        if not user:
            raise AuthError("User not found")

        password_hash = get_password_hash(new_password)
        user.password_hash = password_hash
        user.token_version += 1
        user.updated_at = datetime.now(timezone.utc)

        cred = await self._get_credentials(user.id)
        cred.password_hash = password_hash
        cred.failed_login_count = 0
        cred.lockout_count = 0
        cred.locked_until = None
        cred.password_changed_at = datetime.now(timezone.utc)
        cred.must_change_password = True

        result = await self.db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
            )
        )
        for token in result.scalars().all():
            token.revoked_at = datetime.now(timezone.utc)

        return user

    async def seed_admin_if_needed(self) -> Optional[User]:
        password = self.settings.ADMIN_PASSWORD
        if not password:
            return None
        existing = await self.get_user_by_email(self.settings.ADMIN_EMAIL)
        if existing:
            return None
        return await self.create_user(
            email=self.settings.ADMIN_EMAIL,
            full_name="System Administrator",
            password=password,
            role=UserRole.ADMIN,
        )

    # ------------------------------------------------------------------------ MFA

    async def get_mfa_state(self, user_id: uuid.UUID) -> dict:
        mfa = await self._get_mfa(user_id)
        return {"enabled": bool(mfa and mfa.enabled)}

    async def enroll_mfa(self, user_id: uuid.UUID, password: str) -> dict:
        cred = await self._get_credentials(user_id)
        if not verify_password(password, cred.password_hash):
            raise AuthError("Invalid password")
        existing = await self._get_mfa(user_id)
        if existing and existing.enabled:
            raise AuthError("MFA is already enabled")
        if existing is None:
            secret = generate_totp_secret()
            existing = MfaSecret(user_id=user_id, secret=secret, enabled=False)
            self.db.add(existing)
        else:
            secret = existing.secret
        await self.db.flush()
        user = await self.get_user_by_id(user_id)
        return {
            "secret": existing.secret,
            "provisioning_uri": provisioning_uri(existing.secret, user.email),
        }

    async def confirm_mfa(self, user_id: uuid.UUID, code: str) -> None:
        mfa = await self._get_mfa(user_id)
        if not mfa or mfa.enabled:
            raise AuthError("No pending MFA enrollment")
        ok, step = verify_totp(mfa.secret, code)
        if not ok:
            await self._record_security_event("mfa_failed", user_id, "warning", {"stage": "confirm"})
            raise AuthError("Invalid MFA code")
        mfa.enabled = True
        mfa.last_used_counter = step

    async def disable_mfa(self, user_id: uuid.UUID, code: str) -> None:
        mfa = await self._get_mfa(user_id)
        if not mfa or not mfa.enabled:
            raise AuthError("MFA is not enabled")
        ok, _ = verify_totp(mfa.secret, code, mfa.last_used_counter)
        if not ok:
            await self._record_security_event("mfa_failed", user_id, "warning", {"stage": "disable"})
            raise AuthError("Invalid MFA code")
        mfa.enabled = False

    async def verify_mfa_code(self, user_id: uuid.UUID, code: str) -> None:
        mfa = await self._get_mfa(user_id)
        if not mfa or not mfa.enabled:
            raise AuthError("MFA is not enabled")
        ok, step = verify_totp(mfa.secret, code, mfa.last_used_counter)
        if not ok:
            await self._record_security_event("mfa_failed", user_id, "warning", {"stage": "login"})
            raise AuthError("Invalid MFA code")
        mfa.last_used_counter = step

    # ------------------------------------------------------------------ internals

    async def _get_credentials(self, user_id: uuid.UUID) -> Credential:
        result = await self.db.execute(select(Credential).where(Credential.user_id == user_id))
        cred = result.scalar_one_or_none()
        if cred is None:
            user = await self.get_user_by_id(user_id)
            if not user:
                raise AuthError("User not found")
            cred = Credential(
                user_id=user_id,
                password_hash=user.password_hash,
                password_changed_at=datetime.now(timezone.utc),
            )
            self.db.add(cred)
            await self.db.flush()
        return cred

    async def _get_mfa(self, user_id: uuid.UUID) -> Optional[MfaSecret]:
        result = await self.db.execute(select(MfaSecret).where(MfaSecret.user_id == user_id))
        return result.scalar_one_or_none()

    async def _record_login_history(
        self,
        user: Optional[User],
        email: str,
        success: bool,
        reason: str,
        ip_address: Optional[str],
        user_agent: Optional[str],
    ) -> None:
        self.db.add(
            LoginHistory(
                user_id=user.id if user else None,
                email_attempted=email,
                success=success,
                reason=reason,
                ip_address=ip_address,
                user_agent=(user_agent[:300] if user_agent else None),
            )
        )

    async def _record_security_event(
        self,
        event_type: str,
        user_id: Optional[uuid.UUID],
        severity: str,
        detail: Optional[dict],
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        self.db.add(
            SecurityEvent(
                event_type=event_type,
                user_id=user_id,
                severity=severity,
                detail=detail,
                ip_address=ip_address,
                user_agent=(user_agent[:300] if user_agent else None),
                request_id=get_request_id(),
            )
        )

    async def _issue_refresh_token(
        self,
        user: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> tuple[str, RefreshToken]:
        raw_token = secrets.token_urlsafe(48)
        token = RefreshToken(
            user_id=user.id,
            token_hash=self._hash_token(raw_token),
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.add(token)
        await self.db.flush()
        return raw_token, token

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()