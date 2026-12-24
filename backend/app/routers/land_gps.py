import html
import mimetypes
import tempfile
from pathlib import Path
from typing import Any, Optional

import requests
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Document,
    GDACheck,
    GPSObservation,
    LandChecklistItem,
    LandProject,
    LandRiskFlag,
    OwnershipEvent,
    User,
)
from ..security import get_current_user, log_audit
from ..services.gemini_client import gemini_generate_with_file, is_gemini_enabled, parse_json_safely
from ..services.land_engine import (
    build_adaptive_checklist,
    build_default_journey,
    compute_buyer_readiness,
    run_multiple_sale_and_risk_analysis,
)
from ..services.ocr_service import extract_exif_gps

router = APIRouter(tags=["Land Verification & GPS"])

KARNATAKA_DISTRICTS_SAMPLE = [
    {"name": "Bengaluru Urban", "lat": 12.9716, "lon": 77.5946},
    {"name": "Kalaburagi", "lat": 17.3297, "lon": 76.8343},
    {"name": "Mysuru", "lat": 12.2958, "lon": 76.6394},
    {"name": "Mangaluru (Dakshina Kannada)", "lat": 12.9141, "lon": 74.8560},
    {"name": "Hubballi-Dharwad", "lat": 15.3647, "lon": 75.1240},
    {"name": "Belagavi", "lat": 15.8497, "lon": 74.4977},
    {"name": "Shivamogga", "lat": 13.9299, "lon": 75.5681},
    {"name": "Tumakuru", "lat": 13.3379, "lon": 77.1173},
    {"name": "Udupi", "lat": 13.3409, "lon": 74.7421},
    {"name": "Ballari", "lat": 15.1394, "lon": 76.9214},
    {"name": "Bidar", "lat": 17.9104, "lon": 77.5199},
    {"name": "Raichur", "lat": 16.2120, "lon": 77.3439},
]


def _nearest_district(lat: float, lon: float) -> tuple[str, float]:
    def dist_sq(d):
        return (d["lat"] - lat) ** 2 + (d["lon"] - lon) ** 2
    best = min(KARNATAKA_DISTRICTS_SAMPLE, key=dist_sq)
    return best["name"], round((dist_sq(best) ** 0.5) * 111.0, 1)


def _serialize_project_detail(db: Session, proj: LandProject) -> dict:
    checklist = db.query(LandChecklistItem).filter(LandChecklistItem.land_project_id == proj.id).all()
    docs = db.query(Document).filter(Document.land_project_id == proj.id).order_by(Document.created_at.desc()).all()
    events = db.query(OwnershipEvent).filter(OwnershipEvent.land_project_id == proj.id).order_by(OwnershipEvent.event_date.asc(), OwnershipEvent.sort_order.asc()).all()
    flags = db.query(LandRiskFlag).filter(LandRiskFlag.land_project_id == proj.id).all()
    gda_checks = db.query(GDACheck).filter(GDACheck.land_project_id == proj.id).order_by(GDACheck.created_at.desc()).all()
    readiness = compute_buyer_readiness(checklist, flags)

    return {
        "id": proj.id,
        "title": proj.title,
        "property_type": proj.property_type,
        "district": proj.district,
        "taluk": proj.taluk,
        "hobli": proj.hobli,
        "village": proj.village,
        "survey_number": proj.survey_number,
        "surnoc": proj.surnoc,
        "hissa_number": proj.hissa_number,
        "plot_number": proj.plot_number,
        "khata_property_id": proj.khata_property_id,
        "extent_text": proj.extent_text,
        "extent_sqft": proj.extent_sqft,
        "boundaries_json": proj.boundaries_json or {},
        "seller_name": proj.seller_name,
        "claimed_basis": proj.claimed_basis,
        "proposed_value_inr": proj.proposed_value_inr,
        "doc_period_years": proj.doc_period_years,
        "latitude": proj.latitude,
        "longitude": proj.longitude,
        "status": proj.status,
        "journey": proj.journey_json or build_default_journey(),
        "is_demo": proj.is_demo,
        "created_at": proj.created_at.isoformat() if proj.created_at else None,
        "checklist": [
            {
                "id": c.id, "doc_type": c.doc_type, "label": c.label, "category": c.category,
                "is_recommended": c.is_recommended, "reason": c.reason, "status": c.status,
                "linked_document_id": c.linked_document_id, "notes": c.notes,
            }
            for c in checklist
        ],
        "documents": [
            {
                "id": d.id, "original_filename": d.original_filename,
                "effective_doc_type": d.user_doc_type or d.detected_doc_type,
                "confidence_score": d.confidence_score,
                "extracted_fields": d.extracted_fields,
                "verification_status": d.verification_status,
                "sha256_hash": d.sha256_hash,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in docs
        ],
        "ownership_events": [
            {
                "id": e.id, "document_id": e.document_id, "transferor_name": e.transferor_name,
                "transferee_name": e.transferee_name, "document_type": e.document_type,
                "registration_no": e.registration_no, "event_date": e.event_date,
                "survey_number": e.survey_number, "extent_text": e.extent_text,
                "consideration_inr": e.consideration_inr, "ocr_confidence": e.ocr_confidence,
                "verification_status": e.verification_status, "discrepancy_note": e.discrepancy_note,
            }
            for e in events
        ],
        "risk_flags": [
            {
                "id": f.id, "severity": f.severity, "category": f.category,
                "status_label": f.status_label, "title": f.title, "explanation": f.explanation,
                "source_docs": f.source_docs_json or [], "recommended_action": f.recommended_action,
            }
            for f in flags
        ],
        "gda_checks": [
            {
                "id": g.id, "layout_approval_no": g.layout_approval_no, "layout_name": g.layout_name,
                "plot_number": g.plot_number, "survey_number": g.survey_number,
                "dimensions_text": g.dimensions_text, "boundaries_text": g.boundaries_text,
                "allotment_ref": g.allotment_ref, "conversion_ref": g.conversion_ref,
                "khata_ref": g.khata_ref, "comparison_notes": g.comparison_notes,
                "official_status": g.official_status, "created_at": g.created_at.isoformat() if g.created_at else None,
            }
            for g in gda_checks
        ],
        "readiness": readiness,
    }


@router.get("/land/projects")
def list_land_projects(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    projects = (
        db.query(LandProject)
        .filter(LandProject.owner_user_id == user.id)
        .order_by(LandProject.updated_at.desc())
        .all()
    )
    items = []
    for p in projects:
        cl = db.query(LandChecklistItem).filter(LandChecklistItem.land_project_id == p.id).all()
        fl = db.query(LandRiskFlag).filter(LandRiskFlag.land_project_id == p.id).all()
        items.append({
            "id": p.id, "title": p.title, "property_type": p.property_type,
            "district": p.district, "village": p.village, "survey_number": p.survey_number,
            "plot_number": p.plot_number, "seller_name": p.seller_name,
            "extent_text": p.extent_text, "is_demo": p.is_demo, "status": p.status,
            "readiness": compute_buyer_readiness(cl, fl),
            "created_at": p.created_at.isoformat() if p.created_at else None,
        })
    return {"projects": items}


class CreateLandProjectRequest(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    property_type: str = "agricultural"
    district: str = Field(min_length=2)
    taluk: Optional[str] = None
    hobli: Optional[str] = None
    village: Optional[str] = None
    survey_number: Optional[str] = None
    surnoc: Optional[str] = None
    hissa_number: Optional[str] = None
    plot_number: Optional[str] = None
    khata_property_id: Optional[str] = None
    extent_text: Optional[str] = None
    boundaries_json: Optional[dict[str, str]] = None
    seller_name: Optional[str] = None
    claimed_basis: Optional[str] = None
    proposed_value_inr: Optional[float] = None
    doc_period_years: Optional[int] = 30
    latitude: Optional[float] = None
    longitude: Optional[float] = None


@router.post("/land/projects", status_code=201)
def create_land_project(
    payload: CreateLandProjectRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = LandProject(
        owner_user_id=user.id,
        title=payload.title.strip(),
        property_type=payload.property_type,
        district=payload.district.strip(),
        taluk=payload.taluk,
        hobli=payload.hobli,
        village=payload.village,
        survey_number=payload.survey_number,
        surnoc=payload.surnoc,
        hissa_number=payload.hissa_number,
        plot_number=payload.plot_number,
        khata_property_id=payload.khata_property_id,
        extent_text=payload.extent_text,
        boundaries_json=payload.boundaries_json or {},
        seller_name=payload.seller_name,
        claimed_basis=payload.claimed_basis,
        proposed_value_inr=payload.proposed_value_inr,
        doc_period_years=payload.doc_period_years or 30,
        latitude=payload.latitude,
        longitude=payload.longitude,
        journey_json=build_default_journey(),
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)

    for ci in build_adaptive_checklist(proj.property_type):
        db.add(LandChecklistItem(land_project_id=proj.id, **ci))
    db.commit()

    log_audit(db, action="LAND_PROJECT_CREATE", resource_type="land_project", resource_id=proj.id, user=user, status_code=201, request=request)
    return _serialize_project_detail(db, proj)


@router.get("/land/projects/{project_id}")
def get_land_project(project_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    proj = db.query(LandProject).filter(LandProject.id == project_id, LandProject.owner_user_id == user.id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Land verification project not found.")
    return _serialize_project_detail(db, proj)


class ChecklistPatch(BaseModel):
    status: str
    notes: Optional[str] = None


@router.patch("/land/checklist/{item_id}")
def update_checklist_item(item_id: str, payload: ChecklistPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.query(LandChecklistItem).filter(LandChecklistItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Checklist item not found.")
    proj = db.query(LandProject).filter(LandProject.id == item.land_project_id, LandProject.owner_user_id == user.id).first()
    if not proj:
        raise HTTPException(status_code=403, detail="Not authorized.")
    if payload.status not in ("pending", "uploaded", "verified", "not_applicable"):
        raise HTTPException(status_code=400, detail="Invalid status.")
    item.status = payload.status
    if payload.notes is not None:
        item.notes = payload.notes
    db.commit()
    return {"status": item.status, "id": item.id}


class OwnershipEventCreate(BaseModel):
    transferor_name: Optional[str] = None
    transferee_name: str
    document_type: str
    registration_no: Optional[str] = None
    event_date: Optional[str] = None
    survey_number: Optional[str] = None
    extent_text: Optional[str] = None
    consideration_inr: Optional[float] = None
    discrepancy_note: Optional[str] = None


@router.post("/land/projects/{project_id}/ownership-events", status_code=201)
def add_ownership_event(
    project_id: str,
    payload: OwnershipEventCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = db.query(LandProject).filter(LandProject.id == project_id, LandProject.owner_user_id == user.id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Land project not found.")
    ev = OwnershipEvent(
        land_project_id=proj.id,
        transferor_name=payload.transferor_name,
        transferee_name=payload.transferee_name,
        document_type=payload.document_type,
        registration_no=payload.registration_no,
        event_date=payload.event_date,
        survey_number=payload.survey_number or proj.survey_number,
        extent_text=payload.extent_text or proj.extent_text,
        consideration_inr=payload.consideration_inr,
        discrepancy_note=payload.discrepancy_note,
        sort_order=db.query(OwnershipEvent).filter(OwnershipEvent.land_project_id == proj.id).count() + 1,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return {"id": ev.id, "status": "added"}


@router.delete("/land/ownership-events/{event_id}")
def delete_ownership_event(event_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ev = db.query(OwnershipEvent).filter(OwnershipEvent.id == event_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Ownership event not found.")
    proj = db.query(LandProject).filter(LandProject.id == ev.land_project_id, LandProject.owner_user_id == user.id).first()
    if not proj:
        raise HTTPException(status_code=403, detail="Not authorized.")
    db.delete(ev)
    db.commit()
    return {"status": "deleted"}


@router.post("/land/projects/{project_id}/analyze-risks")
def analyze_project_risks(project_id: str, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    proj = db.query(LandProject).filter(LandProject.id == project_id, LandProject.owner_user_id == user.id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Land project not found.")
    db.query(LandRiskFlag).filter(LandRiskFlag.land_project_id == proj.id).delete()
    docs = db.query(Document).filter(Document.land_project_id == proj.id).all()
    events = db.query(OwnershipEvent).filter(OwnershipEvent.land_project_id == proj.id).all()
    checklist = db.query(LandChecklistItem).filter(LandChecklistItem.land_project_id == proj.id).all()
    new_flags = run_multiple_sale_and_risk_analysis(proj, docs, events, checklist)
    for f in new_flags:
        db.add(LandRiskFlag(land_project_id=proj.id, **f))
    has_red = any(f["severity"] == "red" for f in new_flags)
    proj.status = "review_required" if has_red else "in_review"
    db.commit()
    log_audit(db, action="LAND_RISK_ANALYSIS", resource_type="land_project", resource_id=proj.id, user=user, details={"flag_count": len(new_flags)}, request=request)
    return _serialize_project_detail(db, proj)


class GDACheckRequest(BaseModel):
    layout_approval_no: Optional[str] = None
    layout_name: Optional[str] = None
    plot_number: Optional[str] = None
    survey_number: Optional[str] = None
    dimensions_text: Optional[str] = None
    boundaries_text: Optional[str] = None
    allotment_ref: Optional[str] = None
    conversion_ref: Optional[str] = None
    khata_ref: Optional[str] = None


@router.post("/land/projects/{project_id}/gda-check", status_code=201)
def run_gda_check(project_id: str, payload: GDACheckRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    proj = db.query(LandProject).filter(LandProject.id == project_id, LandProject.owner_user_id == user.id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Land project not found.")
    notes = []
    if proj.plot_number and payload.plot_number and proj.plot_number.strip().lower() != payload.plot_number.strip().lower():
        notes.append(f"MISMATCH: Project plot '{proj.plot_number}' differs from GDA entry '{payload.plot_number}'.")
    if proj.survey_number and payload.survey_number and proj.survey_number.strip().lower() != payload.survey_number.strip().lower():
        notes.append(f"MISMATCH: Project survey '{proj.survey_number}' differs from GDA entry '{payload.survey_number}'.")
    if not payload.conversion_ref:
        notes.append("MISSING: Land conversion reference not entered — confirm conversion separately from layout approval.")
    if not payload.khata_ref:
        notes.append("PENDING: Khata / property tax record reference not entered.")
    notes.append("IMPORTANT: GDA layout approval does NOT prove legal ownership or defect-free title. Confirm directly with GDA office.")
    rec = GDACheck(
        land_project_id=proj.id,
        layout_approval_no=payload.layout_approval_no,
        layout_name=payload.layout_name,
        plot_number=payload.plot_number,
        survey_number=payload.survey_number,
        dimensions_text=payload.dimensions_text,
        boundaries_text=payload.boundaries_text,
        allotment_ref=payload.allotment_ref,
        conversion_ref=payload.conversion_ref,
        khata_ref=payload.khata_ref,
        comparison_notes=notes,
        official_status="manual_official_verification_required",
    )
    db.add(rec)
    db.commit()
    return {"id": rec.id, "comparison_notes": notes, "official_status": rec.official_status}


class JourneyStepUpdate(BaseModel):
    order: int
    status: str  # pending | completed | advocate_review


@router.post("/land/projects/{project_id}/journey-step")
def update_journey_step(project_id: str, payload: JourneyStepUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    proj = db.query(LandProject).filter(LandProject.id == project_id, LandProject.owner_user_id == user.id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Land project not found.")
    if payload.status not in ("pending", "completed", "advocate_review"):
        raise HTTPException(status_code=400, detail="Invalid journey step status.")
    journey = list(proj.journey_json or build_default_journey())
    for step in journey:
        if step.get("order") == payload.order:
            step["status"] = payload.status
    proj.journey_json = journey
    db.commit()
    return {"journey": journey}


@router.get("/land/projects/{project_id}/report")
def export_land_report(project_id: str, format: str = "html", user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    proj = db.query(LandProject).filter(LandProject.id == project_id, LandProject.owner_user_id == user.id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Land project not found.")
    detail = _serialize_project_detail(db, proj)
    if format == "json":
        return {
            "report_notice": "NyayaSaathi Due Diligence Preparation Report — NOT a guarantee of clear title or legal opinion.",
            "project": detail,
        }

    def esc(v: Any) -> str:
        return html.escape(str(v or "—"))

    flags_html = "".join(
        f"<div style='border-left:4px solid {'#dc2626' if f['severity']=='red' else ('#d97706' if f['severity']=='amber' else ('#16a34a' if f['severity']=='green' else '#64748b'))};padding:8px 12px;margin:8px 0;background:#f8fafc;'>"
        f"<strong>[{esc(f['severity'].upper())}] {esc(f['title'])}</strong> — <em>{esc(f['status_label'])}</em><br/>"
        f"{esc(f['explanation'])}<br/><small><strong>Next action:</strong> {esc(f['recommended_action'])}</small></div>"
        for f in detail["risk_flags"]
    )
    events_html = "".join(
        f"<tr><td>{esc(e['event_date'])}</td><td>{esc(e['document_type'])}</td><td>{esc(e['transferor_name'])} → {esc(e['transferee_name'])}</td><td>{esc(e['registration_no'])}</td><td>{esc(e['extent_text'])}</td></tr>"
        for e in detail["ownership_events"]
    )
    body = f"""<!doctype html><html><head><meta charset='utf-8'><title>NyayaSaathi Land Report - {esc(proj.title)}</title>
    <style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:920px;margin:24px auto;padding:0 16px;color:#0f172a;}}table{{width:100%;border-collapse:collapse;margin:12px 0;}}th,td{{border:1px solid #cbd5e1;padding:6px 8px;text-align:left;font-size:13px;}}th{{background:#f1f5f9;}}.warn{{background:#fef3c7;border:1px solid #f59e0b;padding:12px;border-radius:6px;margin:16px 0;font-size:13px;}}</style>
    </head><body>
    <h1>NyayaSaathi — Karnataka Land Due Diligence Report</h1>
    <div class='warn'><strong>IMPORTANT DISCLAIMER:</strong> This report summarizes user-uploaded documents and entered data only. It does <strong>NOT</strong> certify clear title, label a property "100% safe", or accuse any person of fraud. Verify official records on Bhoomi, Kaveri 2.0, Dishaank, eCourts, and (where applicable) GDA, and obtain a written opinion from an independent advocate.</div>
    <h2>1. Property Summary</h2>
    <table><tr><th>Title</th><td>{esc(proj.title)}</td><th>Type</th><td>{esc(proj.property_type)}</td></tr>
    <tr><th>District / Taluk / Village</th><td>{esc(proj.district)} / {esc(proj.taluk)} / {esc(proj.village)}</td><th>Survey / Hissa / Plot</th><td>{esc(proj.survey_number)} / {esc(proj.hissa_number)} / {esc(proj.plot_number)}</td></tr>
    <tr><th>Extent</th><td>{esc(proj.extent_text)}</td><th>Proposed Seller</th><td>{esc(proj.seller_name)}</td></tr>
    <tr><th>Checklist Readiness</th><td colspan='3'>{detail['readiness']['checklist_completion_pct']}% ({detail['readiness']['recommended_done']}/{detail['readiness']['recommended_total']}) — {esc(detail['readiness']['overall_label'])}</td></tr></table>
    <h2>2. Risk & Discrepancy Flags</h2>{flags_html or '<p>No analysis run yet.</p>'}
    <h2>3. Ownership Timeline</h2>
    <table><tr><th>Date</th><th>Document</th><th>Transfer</th><th>Reg No</th><th>Extent</th></tr>{events_html or '<tr><td colspan=5>No events recorded.</td></tr>'}</table>
    <h2>4. Suggested Questions for Independent Advocate</h2>
    <ul>
      <li>Is the 30+ year title chain complete with certified copies from the Sub-Registrar Office?</li>
      <li>Do current & historical RTC Col. 9/11 entries, mutation records, and EC match the seller's claimed authority?</li>
      <li>Are there any co-owner, heir, minor, POA, mortgage, litigation, or land acquisition risks?</li>
      <li>Do physical boundaries, survey sketch, and (where applicable) DC conversion / GDA layout approval match the deed schedule?</li>
    </ul>
    </body></html>"""
    return HTMLResponse(content=body)


# --- GPS Land Identification ---

class GPSIdentifyRequest(BaseModel):
    input_method: str = "map_pin"  # browser_gps | lat_lng | geotagged_image | map_pin
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_meters: Optional[float] = None
    land_project_id: Optional[str] = None
    save_observation: bool = True


def _reverse_geocode_osm(lat: float, lon: float) -> Optional[dict[str, Any]]:
    """Public OpenStreetMap Nominatim lookup for human-readable locality context ONLY
    (NOT an official Karnataka cadastral/survey/owner lookup)."""
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "jsonv2", "addressdetails": 1, "zoom": 18},
            headers={"User-Agent": "NyayaSaathi-Karnataka-Legal-Assistant/1.0"},
            timeout=6,
        )
        if resp.status_code == 200:
            d = resp.json()
            addr = d.get("address") or {}
            return {
                "display_name": d.get("display_name"),
                "village_or_suburb": addr.get("village") or addr.get("suburb") or addr.get("neighbourhood") or addr.get("town") or addr.get("city"),
                "taluk_or_county": addr.get("county") or addr.get("state_district"),
                "district": addr.get("state_district") or addr.get("city"),
                "state": addr.get("state"),
                "postcode": addr.get("postcode"),
                "source": "OpenStreetMap Nominatim (locality reference only — NOT official revenue/survey record)",
            }
    except Exception:
        return None
    return None


@router.get("/gps/presets")
def get_karnataka_presets():
    return {"districts": KARNATAKA_DISTRICTS_SAMPLE}


@router.post("/gps/identify")
def identify_land_by_gps(payload: GPSIdentifyRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    in_karnataka_bbox = 11.4 <= payload.latitude <= 18.6 and 74.0 <= payload.longitude <= 78.7
    nearest_dist, approx_km = _nearest_district(payload.latitude, payload.longitude)
    osm_place = _reverse_geocode_osm(payload.latitude, payload.longitude)
    matched = {
        "in_karnataka_region": in_karnataka_bbox,
        "nearest_reference_district": nearest_dist if in_karnataka_bbox else None,
        "approx_distance_to_district_center_km": approx_km if in_karnataka_bbox else None,
        "locality_reference": osm_place,
        "survey_number": None,  # NEVER guess survey number without authorized KSRSAC/Dishaank feed
        "owner_name": None,     # NEVER guess owner name
        "official_source": "Dishaank / KSRSAC cadastral feed NOT connected in this environment",
        "dishaank_guidance": "Compare this exact lat/lng point on the official Dishaank app/portal to check survey/hissa boundaries, then upload the RTC/Survey Sketch to NyayaSaathi.",
    }
    match_status = "locality_found_cadastral_pending" if osm_place else ("cadastral_api_unavailable_no_guess" if in_karnataka_bbox else "outside_karnataka_bbox")

    obs_id = None
    if payload.save_observation:
        obs = GPSObservation(
            user_id=user.id,
            land_project_id=payload.land_project_id,
            input_method=payload.input_method,
            latitude=payload.latitude,
            longitude=payload.longitude,
            accuracy_meters=payload.accuracy_meters,
            source_label="User-submitted coordinate + OSM locality ref (No authorized cadastral API)",
            match_status=match_status,
            matched_parcel_json=matched,
            consent_saved=True,
        )
        db.add(obs)
        db.commit()
        obs_id = obs.id

    return {
        "observation_id": obs_id,
        "latitude": payload.latitude,
        "longitude": payload.longitude,
        "accuracy_meters": payload.accuracy_meters,
        "match_status": match_status,
        "matched_parcel": matched,
        "warnings": [
            "GPS location and OpenStreetMap locality are NOT proof of ownership or exact legal property boundaries.",
            "Cadastral parcel polygons and Bhoomi owner lookups are unavailable without authorized KSRSAC/Revenue Dept. access — no survey number or owner is guessed.",
            "Official licensed survey / boundary demarcation may be required before purchase.",
        ],
    }


@router.post("/gps/extract-exif")
async def extract_gps_from_image(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    suffix = Path(file.filename or "photo.jpg").suffix.lower() or ".jpg"
    mime = file.content_type or mimetypes.guess_type(file.filename or "")[0] or "image/jpeg"
    data = await file.read()
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)
    try:
        exif = extract_exif_gps(tmp_path)
    finally:
        tmp_path.unlink(missing_ok=True)

    # Reverse-geocode if EXIF GPS was found
    locality = _reverse_geocode_osm(exif["latitude"], exif["longitude"]) if exif.get("has_gps") else None

    # Run Gemini Vision on the land image to extract visible signs, boards, landmarks & land type clues
    visual_analysis = None
    if is_gemini_enabled() and len(data) > 0:
        prompt = (
            "Inspect this uploaded land/property/document photograph for Karnataka land identification assistance. "
            "RULES: (1) Describe ONLY what is literally visible in the image (e.g., open agricultural field, residential layout plot, painted survey/plot board, street signs, building, boundary wall, crops, waterbody, or document text). "
            "(2) NEVER invent GPS coordinates, village names, survey numbers, or owner names that are not clearly printed in the image. "
            "(3) Return valid JSON ONLY with keys: "
            '{"land_category": "<agricultural|residential_plot|built_property|layout_map_or_doc|other>", '
            '"visible_text": "<any legible signboard/text/numbers printed in photo, else empty>", '
            '"summary": "<concise 2-sentence visual description>", '
            '"location_clues": ["<visible clue such as road type, board, landmark, printed survey no>"], '
            '"verification_next_step": "<what the buyer should verify next>"}'
        )
        raw = gemini_generate_with_file(prompt, data, mime, temperature=0.1, json_mode=True, timeout=45)
        visual_analysis = parse_json_safely(raw)

    return {
        **exif,
        "locality_reference": locality,
        "visual_analysis": visual_analysis,
        "disclaimer": "Visual photo clues and EXIF tags cannot conclusively prove ownership, parcel boundaries, or exact survey number without official verification.",
    }


@router.get("/gps/observations")
def list_gps_observations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    obs = (
        db.query(GPSObservation)
        .filter(GPSObservation.user_id == user.id)
        .order_by(GPSObservation.created_at.desc())
        .limit(25)
        .all()
    )
    return {
        "observations": [
            {
                "id": o.id, "input_method": o.input_method, "latitude": o.latitude, "longitude": o.longitude,
                "accuracy_meters": o.accuracy_meters, "match_status": o.match_status,
                "matched_parcel": o.matched_parcel_json, "created_at": o.created_at.isoformat(),
            }
            for o in obs
        ]
    }
