# * ==============================================================================
# *                          Authentication & Security
# * ==============================================================================

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import logging
from pathlib import Path
import secrets

from config.settings import Settings, get_settings

logger = logging.getLogger(__name__)
_EPHEMERAL_FALLBACK_KEY: bytes | None = None


def validate_production_security(settings: Settings) -> None:
    """Fail fast on insecure defaults when running in production mode."""
    if settings.environment != "production":
        if not settings.auth_secret_key.strip():
            logger.warning(
                "AUTH_SECRET_KEY is not set; using local .auth_secret fallback (development only)."
            )
        return

    errors: list[str] = []
    if len(settings.auth_secret_key.strip()) < 32:
        errors.append("AUTH_SECRET_KEY must be set (min 32 chars) in production.")
    if "*" in settings.cors_allowed_origins:
        errors.append("CORS_ALLOWED_ORIGINS must not contain '*' in production.")
    if errors:
        raise RuntimeError("Insecure production configuration: " + " ".join(errors))


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("ascii"), 200_000
    ).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt, expected_hex = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        candidate_hex = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("ascii"), 200_000
        ).hex()
        return hmac.compare_digest(candidate_hex, expected_hex)
    except Exception:
        return False


def _get_signing_key() -> bytes:
    global _EPHEMERAL_FALLBACK_KEY
    configured = get_settings().auth_secret_key.strip()
    if configured:
        return configured.encode("utf-8")

    secret_file = Path(".auth_secret")
    if secret_file.exists():
        content = secret_file.read_text(encoding="utf-8").strip()
        if content:
            return content.encode("utf-8")

    generated = secrets.token_urlsafe(32)
    try:
        secret_file.write_text(generated, encoding="utf-8")
    except OSError:
        pass
    if _EPHEMERAL_FALLBACK_KEY is None:
        _EPHEMERAL_FALLBACK_KEY = generated.encode("utf-8")
    return _EPHEMERAL_FALLBACK_KEY


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(
    user_id: str,
    role: str,
    token_version: int = 0,
    scope: str = "app",
    impersonated_by: str | None = None,
    expires_minutes: int | None = None,
) -> str:
    settings = get_settings()
    if expires_minutes is not None:
        exp = datetime.now(timezone.utc) + timedelta(minutes=max(1, expires_minutes))
    else:
        exp = datetime.now(timezone.utc) + timedelta(hours=settings.auth_token_expire_hours)
    payload: dict[str, object] = {
        "sub": user_id,
        "role": role,
        "tv": int(token_version),
        "scope": scope,
        "exp": int(exp.timestamp()),
    }
    if impersonated_by:
        payload["imp_by"] = impersonated_by
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(_get_signing_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict | None:
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            _get_signing_key(), payload_b64.encode("ascii"), hashlib.sha256
        ).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            return None
        return payload
    except Exception:
        return None
