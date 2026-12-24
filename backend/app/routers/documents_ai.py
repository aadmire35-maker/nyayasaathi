import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import ALLOWED_UPLOAD_EXTENSIONS, MAX_UPLOAD_MB, ORIGINALS_DIR
from ..database import get_db
from ..models import (
    AIConversation,
    AIMessage,
    Document,
    DocumentComparison,
    DocumentConsent,
    LandChecklistItem,
    LandProject,
    User,
)
from ..security import get_current_user, has_document_access, log_audit
from ..services.ai_service import answer_legal_question, generate_consultation_draft
from ..services.doc_library import SAMPLE_DOC_BY_CODE, SAMPLE_DOCUMENT_LIBRARY
from ..services.ocr_service import (
    TESSERACT_PATH,
    build_document_explanations,
    classify_document,
    compare_document_fields,
    compute_sha256,
    extract_fields,
    extract_text_and_pages,
    gemini_analyze_document,
    get_ocr_capabilities,
)

router = APIRouter(tags=["Documents & Digital Advocate"])


def _serialize_doc(d: Document) -> dict:
    return {
        "id": d.id,
        "owner_user_id": d.owner_user_id,
        "land_project_id": d.land_project_id,
        "case_id": d.case_id,
        "original_filename": d.original_filename,
        "mime_type": d.mime_type,
        "file_size_bytes": d.file_size_bytes,
        "sha256_hash": d.sha256_hash,
        "page_count": d.page_count,
        "detected_doc_type": d.detected_doc_type,
        "user_doc_type": d.user_doc_type,
        "effective_doc_type": d.user_doc_type or d.detected_doc_type,
        "doc_type_label": (SAMPLE_DOC_BY_CODE.get(d.user_doc_type or d.detected_doc_type) or {}).get("name", d.user_doc_type or d.detected_doc_type),
        "confidence_score": d.confidence_score,
        "quality_json": d.quality_json,
        "ocr_engine": d.ocr_engine,
        "extracted_text": d.extracted_text,
        "extracted_fields": d.extracted_fields,
        "page_refs_json": d.page_refs_json,
        "explanation_en": d.explanation_en,
        "explanation_kn": d.explanation_kn,
        "explanation_hi": d.explanation_hi,
        "warning_flags_json": d.warning_flags_json,
        "next_checks_json": d.next_checks_json,
        "verification_status": d.verification_status,
        "user_corrected": d.user_corrected,
        "is_demo": d.is_demo,
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


@router.get("/documents/library/samples")
def get_sample_document_library():
    return {
        "notice": "ALL SAMPLE ENTRIES ARE ILLUSTRATIVE ONLY — NOT GENUINE GOVERNMENT CERTIFICATES.",
        "tesseract_available": bool(TESSERACT_PATH),
        "samples": SAMPLE_DOCUMENT_LIBRARY,
    }


@router.get("/documents")
def list_documents(
    land_project_id: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owned_q = db.query(Document).filter(Document.owner_user_id == user.id)
    if land_project_id:
        owned_q = owned_q.filter(Document.land_project_id == land_project_id)
    owned = owned_q.order_by(Document.created_at.desc()).all()

    consented_ids = [
        c.document_id
        for c in db.query(DocumentConsent)
        .filter(DocumentConsent.granted_to == user.id, DocumentConsent.revoked_at.is_(None))
        .all()
    ]
    shared = []
    if consented_ids and not land_project_id:
        shared = db.query(Document).filter(Document.id.in_(consented_ids)).all()

    return {
        "documents": [_serialize_doc(d) for d in owned],
        "shared_with_me": [_serialize_doc(d) for d in shared],
        "tesseract_available": bool(TESSERACT_PATH),
        "ocr_capabilities": get_ocr_capabilities(),
    }


@router.post("/documents/upload", status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    land_project_id: Optional[str] = Form(default=None),
    case_id: Optional[str] = Form(default=None),
    manual_text: Optional[str] = Form(default=None),
    declared_doc_type: Optional[str] = Form(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw_name = Path(file.filename or "document.bin").name
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_UPLOAD_EXTENSIONS))}",
        )
    content = await file.read()
    max_bytes = MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_MB} MB limit.")
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    # Verify land project ownership if linking
    if land_project_id:
        proj = db.query(LandProject).filter(LandProject.id == land_project_id, LandProject.owner_user_id == user.id).first()
        if not proj:
            raise HTTPException(status_code=404, detail="Target land project not found.")

    storage_key = f"{uuid.uuid4().hex}{ext}"
    dest = ORIGINALS_DIR / storage_key
    dest.write_bytes(content)  # Original file stored untouched / immutable
    sha256_hash = compute_sha256(dest)

    extracted_text, page_refs, page_count, ocr_engine, quality = extract_text_and_pages(
        dest, file.content_type or "application/octet-stream", raw_name
    )
    if manual_text and manual_text.strip():
        extracted_text = (extracted_text + "\n" + manual_text.strip()).strip()
        ocr_engine = ocr_engine + "+user_text"

    # Try Gemini AI document classification + clean field extraction + EN/KN/HI explanation first!
    gemini_doc = gemini_analyze_document(extracted_text, raw_name, declared_doc_type)
    if gemini_doc:
        detected_type = gemini_doc["doc_type"]
        confidence = gemini_doc["confidence"]
        effective_type = declared_doc_type.strip() if declared_doc_type else detected_type
        fields = gemini_doc["extracted_fields"]
        exp_en = gemini_doc["explanation_en"]
        exp_kn = gemini_doc["explanation_kn"]
        exp_hi = gemini_doc["explanation_hi"]
        warnings = list(quality.get("warnings", [])) + gemini_doc["warning_flags"]
        next_checks = gemini_doc["next_checks"]
        ocr_engine = f"{ocr_engine}+gemini_ai"
    else:
        detected_type, confidence = classify_document(extracted_text, raw_name)
        effective_type = declared_doc_type.strip() if declared_doc_type else detected_type
        fields = extract_fields(extracted_text, effective_type)
        exp_en, exp_kn, exp_hi, warnings, next_checks = build_document_explanations(effective_type, confidence, quality, fields)

    doc = Document(
        owner_user_id=user.id,
        land_project_id=land_project_id,
        case_id=case_id,
        original_filename=raw_name,
        storage_key=storage_key,
        mime_type=file.content_type or "application/octet-stream",
        file_size_bytes=len(content),
        sha256_hash=sha256_hash,
        page_count=page_count,
        detected_doc_type=detected_type,
        user_doc_type=declared_doc_type or None,
        confidence_score=confidence,
        quality_json=quality,
        ocr_engine=ocr_engine,
        extracted_text=extracted_text,
        extracted_fields=fields,
        page_refs_json=page_refs,
        explanation_en=exp_en,
        explanation_kn=exp_kn,
        explanation_hi=exp_hi,
        warning_flags_json=warnings,
        next_checks_json=next_checks,
        verification_status="unverified_upload",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Auto-update matching checklist item when linked to a land project
    if land_project_id:
        match_item = (
            db.query(LandChecklistItem)
            .filter(LandChecklistItem.land_project_id == land_project_id, LandChecklistItem.doc_type == effective_type)
            .first()
        )
        if match_item and match_item.status == "pending":
            match_item.status = "uploaded"
            match_item.linked_document_id = doc.id
            db.commit()

    log_audit(
        db,
        action="DOCUMENT_UPLOAD",
        resource_type="document",
        resource_id=doc.id,
        user=user,
        status_code=201,
        details={"filename": raw_name, "sha256": sha256_hash, "detected_type": detected_type},
        request=request,
    )
    return _serialize_doc(doc)


@router.get("/documents/{doc_id}")
def get_document(doc_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if not has_document_access(db, user, doc.owner_user_id, doc.id):
        raise HTTPException(status_code=403, detail="Access denied. Explicit document consent required.")
    return _serialize_doc(doc)


class DocumentUpdateRequest(BaseModel):
    user_doc_type: Optional[str] = None
    extracted_text: Optional[str] = None
    extracted_fields: Optional[dict[str, Any]] = None
    land_project_id: Optional[str] = None


@router.patch("/documents/{doc_id}")
def update_document(
    doc_id: str,
    payload: DocumentUpdateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id, Document.owner_user_id == user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found or not owned by you.")
    if payload.user_doc_type is not None:
        doc.user_doc_type = payload.user_doc_type
    if payload.extracted_text is not None:
        doc.extracted_text = payload.extracted_text
    if payload.extracted_fields is not None:
        doc.extracted_fields = payload.extracted_fields
    if payload.land_project_id is not None:
        doc.land_project_id = payload.land_project_id or None
    doc.user_corrected = True
    eff = doc.user_doc_type or doc.detected_doc_type
    exp_en, exp_kn, exp_hi, warnings, next_checks = build_document_explanations(
        eff, doc.confidence_score, doc.quality_json or {}, doc.extracted_fields or {}
    )
    doc.explanation_en = exp_en
    doc.explanation_kn = exp_kn
    doc.explanation_hi = exp_hi
    doc.warning_flags_json = warnings
    doc.next_checks_json = next_checks
    db.commit()
    db.refresh(doc)
    log_audit(db, action="DOCUMENT_CORRECTION", resource_type="document", resource_id=doc.id, user=user, request=request)
    return _serialize_doc(doc)


@router.get("/documents/{doc_id}/file")
def download_document_file(doc_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if not has_document_access(db, user, doc.owner_user_id, doc.id):
        raise HTTPException(status_code=403, detail="Access denied. Explicit document consent required.")
    path = ORIGINALS_DIR / doc.storage_key
    if not path.exists():
        raise HTTPException(status_code=404, detail="Original file not found in storage.")
    return FileResponse(path, media_type=doc.mime_type, filename=doc.original_filename)


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.owner_user_id == user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = ORIGINALS_DIR / doc.storage_key
    if path.exists():
        path.unlink(missing_ok=True)
    db.delete(doc)
    db.commit()
    log_audit(db, action="DOCUMENT_DELETE", resource_type="document", resource_id=doc_id, user=user, request=request)
    return {"status": "deleted"}


class CompareRequest(BaseModel):
    doc_a_id: str
    doc_b_id: str


@router.post("/documents/compare")
def compare_documents(payload: CompareRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    da = db.query(Document).filter(Document.id == payload.doc_a_id).first()
    db_doc = db.query(Document).filter(Document.id == payload.doc_b_id).first()
    if not da or not db_doc:
        raise HTTPException(status_code=404, detail="One or both documents not found.")
    if not has_document_access(db, user, da.owner_user_id, da.id) or not has_document_access(db, user, db_doc.owner_user_id, db_doc.id):
        raise HTTPException(status_code=403, detail="Access denied to one or both documents.")
    diffs, summary = compare_document_fields(_serialize_doc(da), _serialize_doc(db_doc))
    rec = DocumentComparison(user_id=user.id, doc_a_id=da.id, doc_b_id=db_doc.id, differences_json=diffs, summary=summary)
    db.add(rec)
    db.commit()
    return {
        "doc_a": {"id": da.id, "filename": da.original_filename, "type": da.user_doc_type or da.detected_doc_type},
        "doc_b": {"id": db_doc.id, "filename": db_doc.original_filename, "type": db_doc.user_doc_type or db_doc.detected_doc_type},
        "differences": diffs,
        "summary": summary,
    }


class ShareDocRequest(BaseModel):
    recipient_email: str
    purpose: str = "Legal consultation review"


@router.post("/documents/{doc_id}/share")
def share_document_with_consent(
    doc_id: str,
    payload: ShareDocRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == doc_id, Document.owner_user_id == user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    recipient = db.query(User).filter(User.email == payload.recipient_email.strip().lower()).first()
    if not recipient:
        raise HTTPException(status_code=404, detail="Recipient account not found.")
    consent = DocumentConsent(
        document_id=doc.id,
        granted_by=user.id,
        granted_to=recipient.id,
        purpose=payload.purpose,
    )
    db.add(consent)
    db.commit()
    log_audit(db, action="DOCUMENT_CONSENT_GRANTED", resource_type="document", resource_id=doc.id, user=user, details={"recipient": recipient.email}, request=request)
    return {"status": "shared_with_consent", "recipient": recipient.email, "purpose": payload.purpose}


# --- AI Digital Advocate ---

class AskAIRequest(BaseModel):
    question: str
    conversation_id: Optional[str] = None
    language: str = "en"


@router.get("/advocate-ai/conversations")
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    convs = (
        db.query(AIConversation)
        .filter(AIConversation.user_id == user.id)
        .order_by(AIConversation.updated_at.desc())
        .all()
    )
    return {
        "conversations": [
            {
                "id": c.id,
                "title": c.title,
                "language": c.language,
                "updated_at": c.updated_at.isoformat() if c.updated_at else None,
            }
            for c in convs
        ]
    }


@router.get("/advocate-ai/conversations/{conv_id}")
def get_conversation(conv_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.query(AIConversation).filter(AIConversation.id == conv_id, AIConversation.user_id == user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = db.query(AIMessage).filter(AIMessage.conversation_id == conv.id).order_by(AIMessage.created_at.asc()).all()
    return {
        "id": conv.id,
        "title": conv.title,
        "language": conv.language,
        "messages": [
            {"id": m.id, "role": m.role, "content": m.content, "structured_json": m.structured_json, "created_at": m.created_at.isoformat()}
            for m in msgs
        ],
    }


@router.post("/advocate-ai/ask")
def ask_digital_advocate(payload: AskAIRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = payload.question.strip()
    if len(q) < 4:
        raise HTTPException(status_code=400, detail="Please describe your legal question in a few words.")
    lang = payload.language if payload.language in ("en", "kn", "hi") else user.preferred_lang
    conv = None
    if payload.conversation_id:
        conv = db.query(AIConversation).filter(AIConversation.id == payload.conversation_id, AIConversation.user_id == user.id).first()
    if not conv:
        conv = AIConversation(user_id=user.id, title=q[:80], language=lang)
        db.add(conv)
        db.commit()
        db.refresh(conv)

    history_rows = (
        db.query(AIMessage)
        .filter(AIMessage.conversation_id == conv.id)
        .order_by(AIMessage.created_at.asc())
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in history_rows]
    db.add(AIMessage(conversation_id=conv.id, role="user", content=q, structured_json={}))
    result = answer_legal_question(db, q, lang, history=history)
    assistant_msg = AIMessage(conversation_id=conv.id, role="assistant", content=result["answer_text"], structured_json=result)
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "conversation_id": conv.id,
        "title": conv.title,
        "message_id": assistant_msg.id,
        "result": result,
    }


@router.post("/advocate-ai/conversations/{conv_id}/draft")
def draft_from_conversation(conv_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.query(AIConversation).filter(AIConversation.id == conv_id, AIConversation.user_id == user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = [
        {"role": m.role, "content": m.content, "structured_json": m.structured_json}
        for m in db.query(AIMessage).filter(AIMessage.conversation_id == conv.id).order_by(AIMessage.created_at.asc()).all()
    ]
    return {"title": conv.title, "draft": generate_consultation_draft(conv.title, msgs)}


@router.delete("/advocate-ai/conversations/{conv_id}")
def delete_conversation(conv_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.query(AIConversation).filter(AIConversation.id == conv_id, AIConversation.user_id == user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"status": "deleted"}
