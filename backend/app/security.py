import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import ACCESS_TOKEN_MINUTES, JWT_ALGORITHM, SECRET_KEY
from .database import get_db
from .models import AuditLog, DocumentConsent, User, UserSession

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        260000,
    ).hex()
    return f"pbkdf2_sha256${salt}${derived}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt, expected_hex = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        derived = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            260000,
        ).hex()
        return hmac.compare_digest(derived, expected_hex)
    except Exception:
        return False


def create_session_token(db: Session, user: User, request: Optional[Request] = None) -> tuple[str, datetime]:
    jti = uuid.uuid4().hex
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ACCESS_TOKEN_MINUTES)
    session_row = UserSession(
        user_id=user.id,
        token_jti=jti,
        ip_address=request.client.host if request and request.client else None,
        user_agent=request.headers.get("user-agent", "")[:290] if request else None,
        expires_at=expires_at,
    )
    db.add(session_row)
    db.commit()
    payload = {
        "sub": user.id,
        "role": user.role,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=JWT_ALGORITHM)
    return token, expires_at


def log_audit(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    user: Optional[User] = None,
    status_code: int = 200,
    details: Optional[dict] = None,
    request: Optional[Request] = None,
):
    entry = AuditLog(
        user_id=user.id if user else None,
        actor_email=user.email if user else None,
        actor_role=user.role if user else None,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        status_code=status_code,
        details_json=details or {},
        ip_address=request.client.host if request and request.client else None,
    )
    db.add(entry)
    db.commit()


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
        )
    jti = payload.get("jti")
    user_id = payload.get("sub")
    if not jti or not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token.")

    session_row = (
        db.query(UserSession)
        .filter(UserSession.token_jti == jti, UserSession.user_id == user_id)
        .first()
    )
    if not session_row or session_row.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has been revoked.")

    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not active.")
    return user


def require_roles(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _checker(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
        if user.role not in allowed:
            log_audit(
                db,
                action="ACCESS_DENIED",
                resource_type="rbac_endpoint",
                resource_id=request.url.path,
                user=user,
                status_code=403,
                details={"required_roles": sorted(allowed), "user_role": user.role},
                request=request,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized to access this workspace.",
            )
        return user

    return _checker


def has_document_access(db: Session, user: User, owner_user_id: str, document_id: str) -> bool:
    if owner_user_id == user.id:
        return True
    if user.role == "admin":
        return True
    # Strict privacy: govt officers and advocates CANNOT read private citizen docs unless consented
    consent = (
        db.query(DocumentConsent)
        .filter(
            DocumentConsent.document_id == document_id,
            DocumentConsent.granted_to == user.id,
            DocumentConsent.revoked_at.is_(None),
        )
        .first()
    )
    return consent is not None


def serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "preferred_lang": user.preferred_lang,
        "phone": user.phone,
        "district": user.district,
        "mfa_enabled": user.mfa_enabled,
        "is_active": user.is_active,
        "is_demo": user.is_demo,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }
