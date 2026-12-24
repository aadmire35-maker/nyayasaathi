import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..config import ALLOWED_EVIDENCE_EXTENSIONS, MAX_UPLOAD_MB, ORIGINALS_DIR
from ..database import get_db
from ..models import (
    Case,
    CaseTimelineEvent,
    EvidenceItem,
    LawProvision,
    SavedResearch,
    SimulationSession,
    StudentReport,
    User,
)
from ..security import get_current_user, log_audit
from ..services.ai_service import run_courtroom_simulation
from ..services.gemini_client import gemini_generate_text, is_gemini_enabled
from ..services.legal_kb_seed import CASE_CATEGORY_TEMPLATES, CONSTITUTION_TOPICS, LAW_COMPARISONS, STUDENT_TOPICS
from ..services.ocr_service import compute_sha256

router = APIRouter(tags=["Cases, Students, Laws & Simulation"])


# --- Cases & Evidence Management ---

@router.get("/cases/templates/{category}")
def get_case_template(category: str):
    tpl = CASE_CATEGORY_TEMPLATES.get(category, CASE_CATEGORY_TEMPLATES["other"])
    return {"category": category, "template": tpl, "all_categories": [{"code": k, "label": v["label"]} for k, v in CASE_CATEGORY_TEMPLATES.items()]}


@router.get("/cases")
def list_cases(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Case)
    if user.role == "advocate":
        # Advocates see only their own OR explicitly shared cases
        q = q.filter(or_(Case.owner_user_id == user.id, Case.shared_advocate_id == user.id))
    else:
        # Strict privacy: govt officers & citizens see ONLY their own private cases
        q = q.filter(Case.owner_user_id == user.id)
    cases = q.order_by(Case.updated_at.desc()).all()
    return {
        "categories": [{"code": k, "label": v["label"]} for k, v in CASE_CATEGORY_TEMPLATES.items()],
        "cases": [
            {
                "id": c.id, "title": c.title, "category": c.category,
                "category_label": CASE_CATEGORY_TEMPLATES.get(c.category, {}).get("label", c.category),
                "incident_date": c.incident_date, "district": c.district, "status": c.status,
                "is_confidential": c.is_confidential,
                "evidence_count": db.query(EvidenceItem).filter(EvidenceItem.case_id == c.id).count(),
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in cases
        ],
    }


class CreateCaseRequest(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    category: str = "other"
    incident_date: Optional[str] = None
    district: Optional[str] = None
    summary: Optional[str] = None
    is_confidential: bool = False


@router.post("/cases", status_code=201)
def create_case(payload: CreateCaseRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tpl = CASE_CATEGORY_TEMPLATES.get(payload.category, CASE_CATEGORY_TEMPLATES["other"])
    checklist = [{"label": item, "done": False} for item in tpl["checklist"]]
    c = Case(
        owner_user_id=user.id,
        title=payload.title.strip(),
        category=payload.category if payload.category in CASE_CATEGORY_TEMPLATES else "other",
        incident_date=payload.incident_date,
        district=payload.district,
        summary=payload.summary,
        is_confidential=payload.is_confidential,
        checklist_json=checklist,
        safety_note=tpl.get("safety"),
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    db.add(CaseTimelineEvent(case_id=c.id, event_date=payload.incident_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"), title="Case Workspace Created", description=f"Category: {tpl['label']}", event_type="created"))
    db.commit()
    log_audit(db, action="CASE_CREATE", resource_type="case", resource_id=c.id, user=user, status_code=201, request=request)
    return {"id": c.id, "title": c.title, "template": tpl}


@router.get("/cases/{case_id}")
def get_case(case_id: str, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(Case).filter(Case.id == case_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    if c.owner_user_id != user.id and c.shared_advocate_id != user.id:
        log_audit(db, action="ACCESS_DENIED", resource_type="case", resource_id=case_id, user=user, status_code=403, request=request)
        raise HTTPException(status_code=403, detail="Private citizen case files are restricted to the owner and consented advocates.")
    tpl = CASE_CATEGORY_TEMPLATES.get(c.category, CASE_CATEGORY_TEMPLATES["other"])
    evs = db.query(EvidenceItem).filter(EvidenceItem.case_id == c.id).order_by(EvidenceItem.created_at.desc()).all()
    timeline = db.query(CaseTimelineEvent).filter(CaseTimelineEvent.case_id == c.id).order_by(CaseTimelineEvent.event_date.asc()).all()
    return {
        "id": c.id, "title": c.title, "category": c.category, "incident_date": c.incident_date,
        "district": c.district, "summary": c.summary, "status": c.status,
        "is_confidential": c.is_confidential, "checklist": c.checklist_json or [],
        "safety_note": c.safety_note, "template": tpl,
        "evidence": [
            {
                "id": e.id, "evidence_type": e.evidence_type, "title": e.title,
                "original_filename": e.original_filename, "sha256_hash": e.sha256_hash,
                "file_size_bytes": e.file_size_bytes, "source_description": e.source_description,
                "event_date": e.event_date, "user_notes": e.user_notes, "version_no": e.version_no,
                "access_history": e.access_history_json or [],
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in evs
        ],
        "timeline": [
            {"id": t.id, "event_date": t.event_date, "title": t.title, "description": t.description, "event_type": t.event_type}
            for t in timeline
        ],
    }


@router.post("/cases/{case_id}/evidence", status_code=201)
async def add_evidence(
    case_id: str,
    request: Request,
    title: str = Form(...),
    evidence_type: str = Form(default="document"),
    source_description: Optional[str] = Form(default=None),
    event_date: Optional[str] = Form(default=None),
    user_notes: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.query(Case).filter(Case.id == case_id, Case.owner_user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found or not owned by you.")
    raw_name = storage_key = mime_type = sha = None
    fsize = 0
    if file and file.filename:
        raw_name = Path(file.filename).name
        ext = Path(raw_name).suffix.lower()
        if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"Unsupported evidence file extension '{ext}'.")
        content = await file.read()
        if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_MB} MB limit.")
        storage_key = f"ev_{uuid.uuid4().hex}{ext}"
        dest = ORIGINALS_DIR / storage_key
        dest.write_bytes(content)  # Original preserved untouched
        sha = compute_sha256(dest)
        mime_type = file.content_type
        fsize = len(content)

    ev = EvidenceItem(
        case_id=c.id, owner_user_id=user.id, evidence_type=evidence_type, title=title.strip(),
        original_filename=raw_name, storage_key=storage_key, mime_type=mime_type,
        file_size_bytes=fsize, sha256_hash=sha, source_description=source_description,
        event_date=event_date, user_notes=user_notes,
        access_history_json=[{"action": "UPLOADED_IMMUTABLE", "by": user.email, "at": datetime.now(timezone.utc).isoformat()}],
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    log_audit(db, action="EVIDENCE_ADDED", resource_type="evidence", resource_id=ev.id, user=user, status_code=201, details={"sha256": sha}, request=request)
    return {"id": ev.id, "sha256_hash": sha, "original_filename": raw_name}


@router.get("/cases/{case_id}/evidence/{ev_id}/file")
def download_evidence_file(case_id: str, ev_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(Case).filter(Case.id == case_id).first()
    if not c or (c.owner_user_id != user.id and c.shared_advocate_id != user.id):
        raise HTTPException(status_code=403, detail="Access denied.")
    ev = db.query(EvidenceItem).filter(EvidenceItem.id == ev_id, EvidenceItem.case_id == case_id).first()
    if not ev or not ev.storage_key:
        raise HTTPException(status_code=404, detail="Evidence file not found.")
    path = ORIGINALS_DIR / ev.storage_key
    if not path.exists():
        raise HTTPException(status_code=404, detail="File missing from vault.")
    hist = list(ev.access_history_json or [])
    hist.append({"action": "DOWNLOADED", "by": user.email, "at": datetime.now(timezone.utc).isoformat()})
    ev.access_history_json = hist
    db.commit()
    return FileResponse(path, media_type=ev.mime_type or "application/octet-stream", filename=ev.original_filename or "evidence")


@router.get("/cases/{case_id}/evidence-index")
def export_evidence_index(case_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(Case).filter(Case.id == case_id, Case.owner_user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    evs = db.query(EvidenceItem).filter(EvidenceItem.case_id == c.id).order_by(EvidenceItem.created_at.asc()).all()
    return {
        "case_title": c.title,
        "category": c.category,
        "note": "Exportable evidence index for BSA Sec 63 readiness & advocate review. Originals preserved untouched.",
        "items": [
            {
                "sl_no": i + 1, "title": e.title, "type": e.evidence_type,
                "filename": e.original_filename, "event_date": e.event_date,
                "sha256_hash": e.sha256_hash, "source": e.source_description, "notes": e.user_notes,
            }
            for i, e in enumerate(evs)
        ],
    }


class TimelineEventRequest(BaseModel):
    event_date: str
    title: str
    description: Optional[str] = None
    event_type: str = "update"


@router.post("/cases/{case_id}/timeline", status_code=201)
def add_timeline_event(case_id: str, payload: TimelineEventRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.query(Case).filter(Case.id == case_id, Case.owner_user_id == user.id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Case not found.")
    ev = CaseTimelineEvent(case_id=c.id, event_date=payload.event_date, title=payload.title, description=payload.description, event_type=payload.event_type)
    db.add(ev)
    db.commit()
    return {"id": ev.id}


# --- Student Rights Portal ---

@router.get("/student/topics")
def list_student_topics():
    return {
        "notice": "Trauma-informed private support workspace. Reports are NOT auto-disclosed to any college or institution. Verify all helpline numbers before production use.",
        "topics": STUDENT_TOPICS,
    }


@router.get("/student/reports")
def list_student_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    reports = db.query(StudentReport).filter(StudentReport.user_id == user.id).order_by(StudentReport.created_at.desc()).all()
    return {
        "reports": [
            {
                "id": r.id, "topic": r.topic, "institution_type": r.institution_type,
                "incident_summary": r.incident_summary, "privacy_mode": r.privacy_mode,
                "status": r.status, "guidance": r.guidance_json, "draft_complaint": r.draft_complaint,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in reports
        ]
    }


class StudentReportRequest(BaseModel):
    topic: str
    institution_type: Optional[str] = "College / University"
    incident_summary: str = Field(min_length=10)
    desired_support: Optional[str] = "Information & confidential draft"


@router.post("/student/reports", status_code=201)
def create_student_report(payload: StudentReportRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    topic_info = next((t for t in STUDENT_TOPICS if t["id"] == payload.topic), STUDENT_TOPICS[0])
    draft = None
    if is_gemini_enabled():
        draft = gemini_generate_text(
            f"Write a compassionate, trauma-informed, clear CONFIDENTIAL DRAFT student grievance (NOT sent to any institution) for Karnataka, India.\n"
            f"Topic: {topic_info['title']}\nInstitution Type: {payload.institution_type}\n"
            f"Student's reported summary (treat as allegations, preserve confidentiality): {payload.incident_summary}\n"
            f"Potentially relevant frameworks: {', '.join(topic_info['laws'])}\n"
            f"Escalation path: {' -> '.join(topic_info['escalation'])}\n"
            f"Mark header strictly as 'CONFIDENTIAL PRIVATE DRAFT — NOT DISCLOSED TO ANY INSTITUTION'.",
            temperature=0.2,
            timeout=35,
        )
    if not draft:
        draft = (
            f"CONFIDENTIAL DRAFT GRIEVANCE ({topic_info['title']})\n"
            f"Institution Type: {payload.institution_type}\n"
            f"Status: PRIVATE DRAFT — NOT SENT TO ANY INSTITUTION\n\n"
            f"Summary of incident (in reporter's words):\n{payload.incident_summary}\n\n"
            f"Potentially relevant provisions: {', '.join(topic_info['laws'])}\n"
            f"Possible escalation path: {' → '.join(topic_info['escalation'])}\n"
            f"Suggested evidence to keep safe: {', '.join(topic_info['evidence'])}\n"
        )
    rep = StudentReport(
        user_id=user.id,
        topic=payload.topic,
        institution_type=payload.institution_type,
        incident_summary=payload.incident_summary,
        desired_support=payload.desired_support,
        privacy_mode="private_draft",
        status="saved_confidential",
        guidance_json=topic_info,
        draft_complaint=draft,
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)
    log_audit(db, action="STUDENT_PRIVATE_DRAFT_SAVE", resource_type="student_report", resource_id=rep.id, user=user, status_code=201, request=request)
    return {"id": rep.id, "guidance": topic_info, "draft_complaint": draft}


@router.delete("/student/reports/{report_id}")
def delete_student_report(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rep = db.query(StudentReport).filter(StudentReport.id == report_id, StudentReport.user_id == user.id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found.")
    db.delete(rep)
    db.commit()
    return {"status": "deleted"}


# --- Laws, Constitution & Saved Research ---

@router.get("/laws")
def list_laws(
    q: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    act: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(LawProvision)
    if category:
        query = query.filter(LawProvision.category == category)
    if act:
        query = query.filter(LawProvision.act_short_code == act)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                LawProvision.title.ilike(like),
                LawProvision.section_number.ilike(like),
                LawProvision.act_name.ilike(like),
                LawProvision.keywords.ilike(like),
                LawProvision.simple_en.ilike(like),
                LawProvision.statutory_text.ilike(like),
            )
        )
    laws = query.order_by(LawProvision.act_short_code.asc(), LawProvision.section_number.asc()).all()
    all_cats = sorted({l.category for l in db.query(LawProvision).all()})
    all_acts = sorted({l.act_short_code for l in db.query(LawProvision).all()})
    return {
        "categories": all_cats,
        "acts": all_acts,
        "laws": [
            {
                "id": l.id, "act_name": l.act_name, "act_short_code": l.act_short_code,
                "section_number": l.section_number, "title": l.title, "category": l.category,
                "jurisdiction": l.jurisdiction, "statutory_text": l.statutory_text,
                "simple_en": l.simple_en, "simple_kn": l.simple_kn, "simple_hi": l.simple_hi,
                "ingredients": l.ingredients_json or [], "exceptions_text": l.exceptions_text,
                "cognizable_status": l.cognizable_status, "bailable_status": l.bailable_status,
                "punishment_range": l.punishment_range, "procedure_summary": l.procedure_summary,
                "amendment_status": l.amendment_status, "source_url": l.source_url,
                "last_verified_date": l.last_verified_date,
            }
            for l in laws
        ],
        "disclaimer": "Statutory punishment ceilings are NOT predicted sentences. Actual outcomes depend on facts, evidence, and judicial discretion.",
    }


@router.get("/laws/comparisons")
def get_law_comparisons():
    return {"comparisons": LAW_COMPARISONS}


@router.get("/constitution/topics")
def get_constitution_topics():
    return {"topics": CONSTITUTION_TOPICS}


@router.get("/research/saved")
def list_saved_research(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(SavedResearch).filter(SavedResearch.user_id == user.id).order_by(SavedResearch.created_at.desc()).all()
    return {
        "items": [
            {"id": i.id, "item_type": i.item_type, "title": i.title, "summary": i.summary, "source_url": i.source_url, "created_at": i.created_at.isoformat()}
            for i in items
        ]
    }


class SaveResearchRequest(BaseModel):
    item_type: str = "law"
    title: str
    reference_id: Optional[str] = None
    summary: Optional[str] = None
    source_url: Optional[str] = None


@router.post("/research/saved", status_code=201)
def save_research(payload: SaveResearchRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = SavedResearch(user_id=user.id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id}


@router.delete("/research/saved/{item_id}")
def delete_saved_research(item_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.query(SavedResearch).filter(SavedResearch.id == item_id, SavedResearch.user_id == user.id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found.")
    db.delete(item)
    db.commit()
    return {"status": "deleted"}


# --- Educational Courtroom Simulation ---

@router.get("/simulation/sessions")
def list_simulations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sessions = db.query(SimulationSession).filter(SimulationSession.user_id == user.id).order_by(SimulationSession.created_at.desc()).all()
    return {
        "sessions": [
            {"id": s.id, "title": s.title, "category": s.category, "analysis": s.analysis_json, "created_at": s.created_at.isoformat()}
            for s in sessions
        ]
    }


class RunSimulationRequest(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    category: str = "property_dispute"
    facts_text: str = Field(min_length=15)
    evidence_notes: Optional[str] = ""


@router.post("/simulation/run", status_code=201)
def run_simulation(payload: RunSimulationRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    analysis = run_courtroom_simulation(db, payload.title, payload.category, payload.facts_text, payload.evidence_notes or "")
    sess = SimulationSession(
        user_id=user.id,
        title=payload.title,
        category=payload.category,
        facts_text=payload.facts_text,
        evidence_notes=payload.evidence_notes,
        analysis_json=analysis,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return {"id": sess.id, "title": sess.title, "analysis": analysis}
