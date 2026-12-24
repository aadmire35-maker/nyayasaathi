from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..config import ALL_ROLES, GOVT_COMPLIANCE_ROLES, ROLE_LABELS, SELF_REGISTERABLE_ROLES
from ..database import get_db
from ..models import (
    AIConversation,
    Appointment,
    AuditLog,
    Case,
    Document,
    GovtCourtOrder,
    LandProject,
    LawProvision,
    Notification,
    SavedResearch,
    StudentReport,
    User,
    UserSession,
)
from ..security import (
    create_session_token,
    get_current_user,
    hash_password,
    log_audit,
    serialize_user,
    verify_password,
)
from ..seed import DEMO_PASSWORD

router = APIRouter(tags=["Auth & Dashboard"])


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    role: str = "citizen"
    preferred_lang: str = "en"
    district: Optional[str] = None
    phone: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    preferred_lang: Optional[str] = None
    district: Optional[str] = None
    phone: Optional[str] = None


@router.get("/users/roles")
def list_roles():
    return {
        "roles": [
            {
                "code": r,
                "label": ROLE_LABELS[r],
                "self_registerable": r in SELF_REGISTERABLE_ROLES,
                "govt_compliance_access": r in GOVT_COMPLIANCE_ROLES,
            }
            for r in ALL_ROLES
        ],
        "demo_password_hint": DEMO_PASSWORD,
    }


@router.post("/auth/register", status_code=201)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if payload.role not in SELF_REGISTERABLE_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Privileged roles (admin, govt officers, researcher, auditor) require administrator provisioning.",
        )
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    lang = payload.preferred_lang if payload.preferred_lang in ("en", "kn", "hi") else "en"
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role,
        preferred_lang=lang,
        district=payload.district,
        phone=payload.phone,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token, expires_at = create_session_token(db, user, request)
    log_audit(db, action="USER_REGISTER", resource_type="user", resource_id=user.id, user=user, status_code=201, request=request)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires_at.isoformat(),
        "user": serialize_user(user),
    }


@router.post("/auth/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        log_audit(db, action="LOGIN_FAILED", resource_type="auth", details={"email": email}, status_code=401, request=request)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    token, expires_at = create_session_token(db, user, request)
    log_audit(db, action="USER_LOGIN", resource_type="auth", resource_id=user.id, user=user, status_code=200, request=request)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires_at.isoformat(),
        "user": serialize_user(user),
        "mfa_notice": "MFA is required for privileged roles in production deployment (simulated flag only in local dev)." if user.mfa_enabled else None,
    }


@router.post("/auth/logout")
def logout(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        import jwt
        from ..config import JWT_ALGORITHM, SECRET_KEY
        try:
            payload = jwt.decode(auth.split(" ", 1)[1], SECRET_KEY, algorithms=[JWT_ALGORITHM])
            jti = payload.get("jti")
            if jti:
                sess = db.query(UserSession).filter(UserSession.token_jti == jti).first()
                if sess:
                    sess.revoked_at = datetime.now(timezone.utc)
                    db.commit()
        except Exception:
            pass
    log_audit(db, action="USER_LOGOUT", resource_type="auth", resource_id=user.id, user=user, request=request)
    return {"status": "signed_out"}


@router.get("/auth/me")
def get_me(user: User = Depends(get_current_user)):
    return {"user": serialize_user(user)}


@router.patch("/auth/me")
def update_me(payload: ProfileUpdateRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.full_name:
        user.full_name = payload.full_name.strip()
    if payload.preferred_lang in ("en", "kn", "hi"):
        user.preferred_lang = payload.preferred_lang
    if payload.district is not None:
        user.district = payload.district
    if payload.phone is not None:
        user.phone = payload.phone
    db.commit()
    db.refresh(user)
    log_audit(db, action="PROFILE_UPDATE", resource_type="user", resource_id=user.id, user=user, request=request)
    return {"user": serialize_user(user)}


@router.post("/auth/export-my-data")
def export_my_data(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = {
        "user": serialize_user(user),
        "documents": [
            {"id": d.id, "filename": d.original_filename, "type": d.user_doc_type or d.detected_doc_type, "sha256": d.sha256_hash}
            for d in db.query(Document).filter(Document.owner_user_id == user.id).all()
        ],
        "land_projects": [
            {"id": p.id, "title": p.title, "district": p.district, "survey_number": p.survey_number}
            for p in db.query(LandProject).filter(LandProject.owner_user_id == user.id).all()
        ],
        "cases": [
            {"id": c.id, "title": c.title, "category": c.category, "status": c.status}
            for c in db.query(Case).filter(Case.owner_user_id == user.id).all()
        ],
        "saved_research": [
            {"id": r.id, "title": r.title, "item_type": r.item_type}
            for r in db.query(SavedResearch).filter(SavedResearch.user_id == user.id).all()
        ],
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }
    log_audit(db, action="DATA_EXPORT", resource_type="user", resource_id=user.id, user=user, request=request)
    return data


@router.delete("/auth/my-account")
def delete_my_account(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.is_demo:
        raise HTTPException(status_code=400, detail="Seeded demo accounts cannot be permanently deleted; register a personal account to test deletion.")
    user.is_active = False
    db.commit()
    log_audit(db, action="ACCOUNT_DEACTIVATE", resource_type="user", resource_id=user.id, user=user, request=request)
    return {"status": "deactivated", "note": "Account deactivated per retention workflow."}


@router.get("/dashboard/summary")
def dashboard_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc_count = db.query(Document).filter(Document.owner_user_id == user.id).count()
    land_count = db.query(LandProject).filter(LandProject.owner_user_id == user.id).count()
    case_count = db.query(Case).filter(Case.owner_user_id == user.id).count()
    appt_count = db.query(Appointment).filter(Appointment.client_user_id == user.id).count()
    ai_count = db.query(AIConversation).filter(AIConversation.user_id == user.id).count()
    unread_notif = db.query(Notification).filter(Notification.user_id == user.id, Notification.is_read.is_(False)).count()
    research_count = db.query(SavedResearch).filter(SavedResearch.user_id == user.id).count()
    student_count = db.query(StudentReport).filter(StudentReport.user_id == user.id).count()
    law_count = db.query(LawProvision).count()

    recent_notifs = [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "due_date": n.due_date,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    ]
    recent_docs = [
        {
            "id": d.id,
            "filename": d.original_filename,
            "doc_type": d.user_doc_type or d.detected_doc_type,
            "confidence": d.confidence_score,
            "created_at": d.created_at.isoformat(),
        }
        for d in db.query(Document)
        .filter(Document.owner_user_id == user.id)
        .order_by(Document.created_at.desc())
        .limit(5)
        .all()
    ]
    govt_orders_count = db.query(GovtCourtOrder).count() if user.role in GOVT_COMPLIANCE_ROLES else None
    recent_audit = (
        db.query(AuditLog).filter(AuditLog.user_id == user.id).order_by(AuditLog.created_at.desc()).limit(6).all()
    )

    return {
        "counts": {
            "documents": doc_count,
            "land_projects": land_count,
            "cases": case_count,
            "appointments": appt_count,
            "ai_conversations": ai_count,
            "unread_notifications": unread_notif,
            "saved_research": research_count,
            "student_reports": student_count,
            "laws_indexed": law_count,
            "govt_orders": govt_orders_count,
        },
        "recent_notifications": recent_notifs,
        "recent_documents": recent_docs,
        "recent_activity": [
            {"id": a.id, "action": a.action, "resource_type": a.resource_type, "created_at": a.created_at.isoformat()}
            for a in recent_audit
        ],
        "has_govt_access": user.role in GOVT_COMPLIANCE_ROLES,
    }


@router.get("/search")
def global_search(q: str = Query(min_length=2), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    like = f"%{q.strip()}%"
    laws = [
        {"type": "law", "id": l.id, "title": f"{l.act_short_code} {l.section_number}: {l.title}", "route": "/laws"}
        for l in db.query(LawProvision)
        .filter(or_(LawProvision.title.ilike(like), LawProvision.section_number.ilike(like), LawProvision.keywords.ilike(like), LawProvision.act_name.ilike(like)))
        .limit(6)
        .all()
    ]
    docs = [
        {"type": "document", "id": d.id, "title": d.original_filename, "route": "/documents"}
        for d in db.query(Document)
        .filter(Document.owner_user_id == user.id, or_(Document.original_filename.ilike(like), Document.detected_doc_type.ilike(like)))
        .limit(5)
        .all()
    ]
    land = [
        {"type": "land_project", "id": p.id, "title": p.title, "route": f"/land?project={p.id}"}
        for p in db.query(LandProject)
        .filter(LandProject.owner_user_id == user.id, or_(LandProject.title.ilike(like), LandProject.survey_number.ilike(like), LandProject.district.ilike(like)))
        .limit(5)
        .all()
    ]
    cases = [
        {"type": "case", "id": c.id, "title": c.title, "route": "/cases"}
        for c in db.query(Case)
        .filter(Case.owner_user_id == user.id, or_(Case.title.ilike(like), Case.category.ilike(like)))
        .limit(5)
        .all()
    ]
    return {"query": q, "results": laws + docs + land + cases}
