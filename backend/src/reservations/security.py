"""Password hashing (bcrypt) and stateless JWT access tokens (HS256,
ADR-003). Never log the values that pass through here."""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from reservations.config import settings

ALGORITHM = "HS256"

#: bcrypt only reads the first 72 *bytes* of a password and bcrypt>=5 raises
#: instead of truncating; RegisterRequest enforces the same limit (422).
BCRYPT_MAX_BYTES = 72


def hash_password(password: str) -> str:
    """Hash `password` with bcrypt and a fresh salt; returns the hash as a UTF-8
    string for storage."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Return True iff `password` matches the stored bcrypt `password_hash`.

    A password over BCRYPT_MAX_BYTES can never match (none can be stored), so
    it is simply False rather than bcrypt's ValueError (a 500 at login).
    """
    if len(password.encode("utf-8")) > BCRYPT_MAX_BYTES:
        return False
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(subject: str) -> str:
    """Issue a signed JWT whose `sub` is `subject` (the user id) and which expires
    after `settings.access_token_expire_minutes`."""
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {"sub": subject, "exp": expires_at}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> str:
    """Verify `token`'s signature and expiry and return its `sub` claim.

    Raises:
        jwt.PyJWTError: the token is malformed, tampered with or expired
            (callers in deps.py map this to 401).
    """
    payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    return payload["sub"]
