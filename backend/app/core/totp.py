import time
from typing import Optional

import pyotp

ISSUER_NAME = "CyberIntelX"
TOTP_STEP_SECONDS = 30
TOTP_ALLOWED_DRIFT = 1


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=ISSUER_NAME)


def current_time_step() -> int:
    return int(time.time()) // TOTP_STEP_SECONDS


def verify_totp(secret: str, code: str, last_used_counter: Optional[int] = None) -> tuple[bool, Optional[int]]:
    """Verify a TOTP code allowing +/-1 step drift.

    Returns (ok, time_step). Replay protection: a code whose time step is not
    strictly greater than last_used_counter is rejected.
    """
    totp = pyotp.TOTP(secret)
    now_step = current_time_step()
    for step in range(now_step - TOTP_ALLOWED_DRIFT, now_step + TOTP_ALLOWED_DRIFT + 1):
        if totp.at(step * TOTP_STEP_SECONDS) == code:
            if last_used_counter is not None and step <= last_used_counter:
                return False, None
            return True, step
    return False, None