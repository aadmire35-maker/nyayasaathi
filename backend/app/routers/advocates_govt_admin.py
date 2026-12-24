import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import ALL_ROLES, GOVT_COMPLIANCE_ROLES, LEGAL_KB_ROLES, ORIGINALS_DIR
from ..database import get_db
from ..models import (
    AdvocateProfile,
    Appointment,
    AuditLog,
    DocumentConsent,
    GovtCourtOrder,
    GovtOrderObligation,
    LawProvision,
    LegalUpdate,
    Notification,
    User,
)
from ..security import get_current_user, log_audit, require_roles, serialize_user
from ..services.ai_service import extract_court_order_obligations
from ..services.legal_kb_seed import INTEGRATION_SOURCES
from ..services.ocr_service import compute_sha256, extract_text_and_pages

router = APIRouter(tags=["Advocates, Govt Compliance, Notifications & Admin"])


# --- Human Advocates & Appointments ---

@router.get("/advocates")
def list_advocates(district: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(AdvocateProfile)
    if district:
        q = q.filter(AdvocateProfile.district.ilike(f"%{district}%"))
    profs = q.all()
    return {
        "notice": "All seeded profiles below are ILLUSTRATIVE DEMO PLACEHOLDERS — NOT real or bar-verified advocates. Verification requires Bar Council records & manual review.",
        "advocates": [
            {
                "id": p.id, "display_name": p.display_name, "bar_enrollment_ref": p.bar_enrollment_ref,
                "verification_status": p.verification_status, "practice_areas": p.practice_areas_json or [],
                "district": p.district, "court_location": p.court_location,
                "languages": p.languages_json or [], "consultation_modes": p.consultation_modes_json or [],
                "availability_text": p.availability_text, "fee_range_inr": p.fee_range_inr,
                "bio": p.bio, "is_demo": p.is_demo,
            }
            for p in profs
        ],
    }


@router.get("/appointments")
def list_appointments(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    appts = db.query(Appointment).filter(Appointment.client_user_id == user.id).order_by(Appointment.created_at.desc()).all()
    adv_map = {a.id: a for a in db.query(AdvocateProfile).all()}
    return {
        "appointments": [
            {
                "id": a.id,
                "advocate_name": adv_map[a.advocate_profile_id].display_name if a.advocate_profile_id in adv_map else "Advocate",
                "advocate_is_demo": adv_map[a.advocate_profile_id].is_demo if a.advocate_profile_id in adv_map else True,
                "scheduled_for": a.scheduled_for, "mode": a.mode, "topic": a.topic, "notes": a.notes,
                "consent_acknowledged": a.consent_acknowledged,
                "shared_document_ids": a.shared_document_ids_json or [],
                "status": a.status, "advocate_response": a.advocate_response,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in appts
        ]
    }


class CreateAppointmentRequest(BaseModel):
    advocate_profile_id: str
    scheduled_for: str
    mode: str = "video"
    topic: str = Field(min_length=3)
    notes: Optional[str] = None
    consent_acknowledged: bool
    shared_document_ids: list[str] = []


@router.post("/appointments", status_code=201)
def create_appointment(payload: CreateAppointmentRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not payload.consent_acknowledged:
        raise HTTPException(status_code=400, detail="Explicit consent acknowledgement is required before booking or sharing documents.")
    adv = db.query(AdvocateProfile).filter(AdvocateProfile.id == payload.advocate_profile_id).first()
    if not adv:
        raise HTTPException(status_code=404, detail="Advocate profile not found.")
    appt = Appointment(
        client_user_id=user.id,
        advocate_profile_id=adv.id,
        scheduled_for=payload.scheduled_for,
        mode=payload.mode,
        topic=payload.topic,
        notes=payload.notes,
        consent_acknowledged=True,
        shared_document_ids_json=payload.shared_document_ids,
        status="requested_demo" if adv.is_demo else "requested",
        advocate_response="Demo booking recorded locally. No external advocate was notified." if adv.is_demo else None,
    )
    db.add(appt)
    db.commit()
    db.refresh(appt)
    if adv.user_id:
        for doc_id in payload.shared_document_ids:
            db.add(DocumentConsent(document_id=doc_id, granted_by=user.id, granted_to=adv.user_id, purpose=f"Appointment: {payload.topic}"))
        db.commit()
    db.add(Notification(
        user_id=user.id, category="appointment", title=f"Appointment Request: {payload.topic}",
        message=f"Scheduled for {payload.scheduled_for} ({payload.mode}) with {adv.display_name}.",
        due_date=payload.scheduled_for[:10], is_verified_deadline=False,
    ))
    db.commit()
    log_audit(db, action="APPOINTMENT_BOOK", resource_type="appointment", resource_id=appt.id, user=user, status_code=201, request=request)
    return {"id": appt.id, "status": appt.status}


# --- Restricted Government Court-Order Compliance Workspace ---

@router.get("/govt-compliance/dashboard")
def govt_dashboard(user: User = Depends(require_roles(GOVT_COMPLIANCE_ROLES)), db: Session = Depends(get_db)):
    orders = db.query(GovtCourtOrder).all()
    obls = db.query(GovtOrderObligation).all()
    return {
        "notice": "RESTRICTED GOVERNMENT WORKSPACE — Complementary to LIMBS & eCourts. Requires written agency authorization for official deployment.",
        "stats": {
            "total_orders": len(orders),
            "total_obligations": len(obls),
            "pending_verification": sum(1 for o in obls if o.compliance_status == "pending_verification"),
            "in_progress": sum(1 for o in obls if o.compliance_status == "in_progress"),
            "compliant_verified": sum(1 for o in obls if o.compliance_status == "compliant_verified"),
            "high_risk": sum(1 for o in obls if o.risk_level == "red"),
        },
    }


@router.get("/govt-compliance/orders")
def list_govt_orders(user: User = Depends(require_roles(GOVT_COMPLIANCE_ROLES)), db: Session = Depends(get_db)):
    orders = db.query(GovtCourtOrder).order_by(GovtCourtOrder.created_at.desc()).all()
    result = []
    for o in orders:
        obls = db.query(GovtOrderObligation).filter(GovtOrderObligation.order_id == o.id).all()
        result.append({
            "id": o.id, "authority_name": o.authority_name, "court_name": o.court_name,
            "case_number": o.case_number, "order_date": o.order_date, "summary": o.summary,
            "status": o.status, "sha256_hash": o.sha256_hash, "is_demo": o.is_demo,
            "created_at": o.created_at.isoformat() if o.created_at else None,
            "obligations": [
                {
                    "id": ob.id, "page_number": ob.page_number, "paragraph_ref": ob.paragraph_ref,
                    "source_excerpt": ob.source_excerpt, "extraction_reason": ob.extraction_reason,
                    "obligation_text": ob.obligation_text, "proposed_dept": ob.proposed_dept,
                    "assigned_officer": ob.assigned_officer, "due_date": ob.due_date,
                    "legal_verified_by": ob.legal_verified_by,
                    "legal_verified_at": ob.legal_verified_at.isoformat() if ob.legal_verified_at else None,
                    "compliance_status": ob.compliance_status, "risk_level": ob.risk_level,
                    "escalation_level": ob.escalation_level, "evidence_notes": ob.evidence_notes_json or [],
                }
                for ob in obls
            ],
        })
    return {"orders": result}


@router.post("/govt-compliance/orders", status_code=201)
async def create_govt_order(
    request: Request,
    authority_name: str = Form(...),
    court_name: str = Form(...),
    case_number: str = Form(...),
    order_date: Optional[str] = Form(default=None),
    summary: Optional[str] = Form(default=None),
    order_text: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    user: User = Depends(require_roles({"govt_legal_officer", "admin"})),
    db: Session = Depends(get_db),
):
    raw_name = storage_key = sha = None
    extracted_text = (order_text or "").strip()
    if file and file.filename:
        raw_name = Path(file.filename).name
        ext = Path(raw_name).suffix.lower() or ".pdf"
        content = await file.read()
        storage_key = f"govt_{uuid.uuid4().hex}{ext}"
        dest = ORIGINALS_DIR / storage_key
        dest.write_bytes(content)
        sha = compute_sha256(dest)
        ftxt, _, _, _, _ = extract_text_and_pages(dest, file.content_type or "application/pdf", raw_name)
        extracted_text = (ftxt + "\n" + extracted_text).strip()

    order = GovtCourtOrder(
        uploaded_by=user.id,
        authority_name=authority_name.strip(),
        court_name=court_name.strip(),
        case_number=case_number.strip(),
        order_date=order_date,
        summary=summary,
        original_filename=raw_name,
        storage_key=storage_key,
        sha256_hash=sha,
        raw_text=extracted_text,
        status="pending_legal_verification",
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    extracted = extract_court_order_obligations(extracted_text)
    for ob in extracted:
        db.add(GovtOrderObligation(order_id=order.id, **ob))
    db.commit()

    log_audit(db, action="GOVT_ORDER_UPLOAD", resource_type="govt_order", resource_id=order.id, user=user, status_code=201, details={"obligations_extracted": len(extracted)}, request=request)
    return {"id": order.id, "obligations_extracted": len(extracted)}


class VerifyObligationRequest(BaseModel):
    proposed_dept: Optional[str] = None
    assigned_officer: Optional[str] = None
    due_date: Optional[str] = None
    risk_level: Optional[str] = None
    compliance_status: Optional[str] = None


@router.post("/govt-compliance/obligations/{ob_id}/verify")
def verify_obligation(
    ob_id: str,
    payload: VerifyObligationRequest,
    request: Request,
    user: User = Depends(require_roles({"govt_legal_officer", "admin"})),
    db: Session = Depends(get_db),
):
    ob = db.query(GovtOrderObligation).filter(GovtOrderObligation.id == ob_id).first()
    if not ob:
        raise HTTPException(status_code=404, detail="Obligation not found.")
    if payload.proposed_dept:
        ob.proposed_dept = payload.proposed_dept
    if payload.assigned_officer:
        ob.assigned_officer = payload.assigned_officer
    if payload.due_date is not None:
        ob.due_date = payload.due_date or None
    if payload.risk_level in ("green", "amber", "red", "grey"):
        ob.risk_level = payload.risk_level
    ob.legal_verified_by = user.email
    ob.legal_verified_at = datetime.now(timezone.utc)
    ob.compliance_status = payload.compliance_status or "in_progress"
    db.commit()
    log_audit(db, action="GOVT_OBLIGATION_LEGAL_VERIFY", resource_type="govt_obligation", resource_id=ob.id, user=user, request=request)
    return {"id": ob.id, "compliance_status": ob.compliance_status, "verified_by": ob.legal_verified_by}


class EvidenceNoteRequest(BaseModel):
    evidence_note: str
    mark_status: Optional[str] = None


@router.post("/govt-compliance/obligations/{ob_id}/evidence")
def add_govt_evidence_note(
    ob_id: str,
    payload: EvidenceNoteRequest,
    request: Request,
    user: User = Depends(require_roles({"govt_dept_officer", "govt_legal_officer", "admin"})),
    db: Session = Depends(get_db),
):
    ob = db.query(GovtOrderObligation).filter(GovtOrderObligation.id == ob_id).first()
    if not ob:
        raise HTTPException(status_code=404, detail="Obligation not found.")
    notes = list(ob.evidence_notes_json or [])
    notes.append({"note": payload.evidence_note, "by": user.email, "role": user.role, "at": datetime.now(timezone.utc).isoformat()})
    ob.evidence_notes_json = notes
    if payload.mark_status in ("in_progress", "submitted_for_review", "compliant_verified"):
        if payload.mark_status == "compliant_verified" and user.role not in ("govt_legal_officer", "admin"):
            raise HTTPException(status_code=403, detail="Only Legal Cell Officer or Admin can finalize 'compliant_verified' status.")
        ob.compliance_status = payload.mark_status
        if payload.mark_status == "compliant_verified":
            ob.risk_level = "green"
    db.commit()
    log_audit(db, action="GOVT_COMPLIANCE_EVIDENCE", resource_type="govt_obligation", resource_id=ob.id, user=user, request=request)
    return {"id": ob.id, "compliance_status": ob.compliance_status, "evidence_count": len(notes)}


# --- Notifications & Integrations ---

@router.get("/notifications")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.created_at.desc()).all()
    return {
        "notifications": [
            {
                "id": n.id, "category": n.category, "title": n.title, "message": n.message,
                "due_date": n.due_date, "channel": n.channel, "is_read": n.is_read,
                "is_verified_deadline": n.is_verified_deadline,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in items
        ]
    }


class CreateNotificationRequest(BaseModel):
    category: str = "reminder"
    title: str
    message: str
    due_date: Optional[str] = None
    channel: str = "in_app"


@router.post("/notifications", status_code=201)
def create_notification(payload: CreateNotificationRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = Notification(user_id=user.id, **payload.model_dump(), is_verified_deadline=False)
    db.add(n)
    db.commit()
    db.refresh(n)
    return {"id": n.id}


@router.patch("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == user.id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"status": "read"}


@router.get("/integrations")
def list_integrations():
    return {
        "notice": "No unauthorized scraping, CAPTCHA bypassing, or fake 'live' status is used. Manual upload links are clearly labeled.",
        "sources": INTEGRATION_SOURCES,
    }


@router.post("/integrations/{code}/probe")
def probe_integration(code: str):
    src = next((s for s in INTEGRATION_SOURCES if s["code"] == code), None)
    if not src:
        raise HTTPException(status_code=404, detail="Integration source not found.")
    return {
        "code": src["code"],
        "name": src["name"],
        "live_api_connected": False,
        "adapter_status": src["status"],
        "message": f"'{src['name']}' is configured in '{src['status_label']}' mode. No unauthorized connection attempted; use the official URL ({src['official_url']}) and upload downloaded records.",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


# --- Admin, Legal KB & Audit Logs (Restricted) ---

@router.get("/admin/audit-logs")
def get_audit_logs(limit: int = 80, user: User = Depends(require_roles({"admin", "auditor"})), db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 250)).all()
    return {
        "logs": [
            {
                "id": a.id, "actor_email": a.actor_email, "actor_role": a.actor_role,
                "action": a.action, "resource_type": a.resource_type, "resource_id": a.resource_id,
                "status_code": a.status_code, "details": a.details_json, "ip_address": a.ip_address,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in logs
        ]
    }


@router.get("/admin/users")
def admin_list_users(user: User = Depends(require_roles({"admin", "auditor"})), db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.created_at.desc()).all()
    return {"users": [serialize_user(u) for u in users]}


class RolePatch(BaseModel):
    role: str


@router.patch("/admin/users/{target_user_id}/role")
def admin_update_role(
    target_user_id: str,
    payload: RolePatch,
    request: Request,
    user: User = Depends(require_roles({"admin"})),
    db: Session = Depends(get_db),
):
    if payload.role not in ALL_ROLES:
        raise HTTPException(status_code=400, detail="Unknown role.")
    target = db.query(User).filter(User.id == target_user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    old_role = target.role
    target.role = payload.role
    db.commit()
    log_audit(db, action="ADMIN_ROLE_CHANGE", resource_type="user", resource_id=target.id, user=user, details={"from": old_role, "to": payload.role}, request=request)
    return serialize_user(target)


@router.get("/admin/legal-updates")
def list_legal_updates(db: Session = Depends(get_db)):
    items = db.query(LegalUpdate).order_by(LegalUpdate.created_at.desc()).all()
    return {
        "updates": [
            {"id": u.id, "act_or_topic": u.act_or_topic, "summary": u.summary, "effective_date": u.effective_date, "source_url": u.source_url, "status": u.status, "created_at": u.created_at.isoformat()}
            for u in items
        ]
    }


class LegalUpdateCreate(BaseModel):
    act_or_topic: str
    summary: str
    effective_date: Optional[str] = None
    source_url: Optional[str] = None


@router.post("/admin/legal-updates", status_code=201)
def create_legal_update(payload: LegalUpdateCreate, user: User = Depends(require_roles(LEGAL_KB_ROLES)), db: Session = Depends(get_db)):
    u = LegalUpdate(**payload.model_dump(), recorded_by=user.email, status="reviewed")
    db.add(u)
    db.commit()
    return {"id": u.id}


class LawProvisionCreate(BaseModel):
    act_name: str
    act_short_code: str
    section_number: str
    title: str
    category: str
    jurisdiction: str = "Karnataka"
    statutory_text: str
    simple_en: str
    simple_kn: str = ""
    simple_hi: str = ""
    punishment_range: Optional[str] = None
    source_url: Optional[str] = None
    last_verified_date: str


@router.post("/admin/laws", status_code=201)
def add_law_provision(payload: LawProvisionCreate, request: Request, user: User = Depends(require_roles(LEGAL_KB_ROLES)), db: Session = Depends(get_db)):
    data = payload.model_dump()
    if not data["simple_kn"]:
        data["simple_kn"] = data["simple_en"]
    if not data["simple_hi"]:
        data["simple_hi"] = data["simple_en"]
    law = LawProvision(**data, keywords=f"{data['act_short_code']} {data['section_number']} {data['title']}")
    db.add(law)
    db.commit()
    db.refresh(law)
    log_audit(db, action="LEGAL_KB_ADD", resource_type="law_provision", resource_id=law.id, user=user, status_code=201, request=request)
    return {"id": law.id}
