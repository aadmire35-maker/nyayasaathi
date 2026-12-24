"""Idempotent database seed loader. Clearly flags all demo accounts, profiles, and sample records."""

from sqlalchemy.orm import Session

from .models import (
    AdvocateProfile,
    Document,
    GovtCourtOrder,
    GovtOrderObligation,
    LandChecklistItem,
    LandProject,
    LawProvision,
    LegalUpdate,
    Notification,
    OwnershipEvent,
    User,
)
from .security import hash_password
from .services.land_engine import build_adaptive_checklist, build_default_journey, run_multiple_sale_and_risk_analysis
from .services.legal_kb_seed import DEMO_ADVOCATE_PROFILES, LAST_CHECKED_DATE, SEED_LAW_PROVISIONS
from .models import LandRiskFlag

DEMO_PASSWORD = "DemoUser@2026"

DEMO_USERS = [
    ("citizen@nyayasaathi.demo", "Asha Gowda (Demo Citizen)", "citizen", "Bengaluru Urban", "en", False),
    ("buyer@nyayasaathi.demo", "Ramesh Kulkarni (Demo Buyer)", "land_buyer", "Kalaburagi", "en", False),
    ("seller@nyayasaathi.demo", "Demo Seller Account", "land_seller", "Kalaburagi", "kn", False),
    ("student@nyayasaathi.demo", "Kavya Nair (Demo Student)", "student", "Mysuru", "en", False),
    ("advocate@nyayasaathi.demo", "Demo Advocate Account", "advocate", "Bengaluru Urban", "en", False),
    ("researcher@nyayasaathi.demo", "Demo Legal Researcher", "legal_researcher", "Bengaluru Urban", "en", False),
    ("govt@nyayasaathi.demo", "Demo Govt Legal Cell Officer", "govt_legal_officer", "Bengaluru Urban", "en", True),
    ("dept@nyayasaathi.demo", "Demo Govt Dept Officer", "govt_dept_officer", "Bengaluru Urban", "en", True),
    ("admin@nyayasaathi.demo", "Demo Platform Admin", "admin", "Bengaluru Urban", "en", True),
    ("auditor@nyayasaathi.demo", "Demo System Auditor", "auditor", "Bengaluru Urban", "en", True),
]


def seed_database(db: Session):
    # 1. Seed Law Provisions (idempotent by act_short_code + section_number)
    if db.query(LawProvision).count() == 0:
        for lp in SEED_LAW_PROVISIONS:
            db.add(LawProvision(**lp))
        db.commit()

    # 2. Seed Demo Users
    user_map: dict[str, User] = {}
    for email, name, role, district, lang, mfa in DEMO_USERS:
        existing = db.query(User).filter(User.email == email).first()
        if not existing:
            existing = User(
                email=email,
                password_hash=hash_password(DEMO_PASSWORD),
                full_name=name,
                role=role,
                district=district,
                preferred_lang=lang,
                mfa_enabled=mfa,
                is_demo=True,
            )
            db.add(existing)
            db.commit()
            db.refresh(existing)
        user_map[role] = existing

    # 3. Seed Demo Advocate Profiles (EXPLICITLY labeled NOT bar-verified)
    if db.query(AdvocateProfile).count() == 0:
        for idx, prof in enumerate(DEMO_ADVOCATE_PROFILES):
            uid = user_map["advocate"].id if idx == 0 else None
            db.add(AdvocateProfile(user_id=uid, **prof))
        db.commit()

    # 4. Seed one illustrative Land Project for the Demo Buyer (demonstrates duplicate-sale & gap flags)
    buyer = user_map["land_buyer"]
    if db.query(LandProject).filter(LandProject.owner_user_id == buyer.id).count() == 0:
        journey = build_default_journey()
        journey[0]["status"] = "completed"
        journey[1]["status"] = "completed"
        proj = LandProject(
            owner_user_id=buyer.id,
            title="[DEMO] GDA Layout Plot #42 — Illustrative Verification File",
            property_type="gda_layout",
            district="Kalaburagi",
            taluk="Kalaburagi",
            hobli="Kalaburagi",
            village="Sample Village (Illustrative)",
            survey_number="42/2",
            surnoc="*",
            hissa_number="2",
            plot_number="42",
            khata_property_id="DEMO-PID-4202",
            extent_text="2400 sq.ft",
            extent_sqft=2400.0,
            boundaries_json={
                "north": "30 ft Layout Road (Sample)",
                "south": "Plot 43 (Sample)",
                "east": "Plot 41 (Sample)",
                "west": "Civic Amenity Buffer (Sample)",
            },
            seller_name="Demo Seller X",
            claimed_basis="Registered Sale Deed (Illustrative)",
            proposed_value_inr=2800000,
            doc_period_years=30,
            latitude=17.3297,
            longitude=76.8343,
            status="review_required",
            journey_json=journey,
            is_demo=True,
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)

        for ci in build_adaptive_checklist("gda_layout"):
            db.add(LandChecklistItem(land_project_id=proj.id, **ci))

        # Illustrative timeline showing a duplicate-sale conflict flag for testing/review
        events = [
            OwnershipEvent(
                land_project_id=proj.id,
                transferor_name="Original Grantee (Sample)",
                transferee_name="Demo Seller X",
                document_type="Parent Sale Deed",
                registration_no="DEMO-SRO-1999-101",
                event_date="1999-06-14",
                survey_number="42/2",
                extent_text="2400 sq.ft",
                consideration_inr=180000,
                ocr_confidence=0.89,
                verification_status="pending_official_check",
                sort_order=1,
            ),
            OwnershipEvent(
                land_project_id=proj.id,
                transferor_name="Demo Seller X",
                transferee_name="Earlier Buyer Y (Sample)",
                document_type="Sale Deed",
                registration_no="DEMO-SRO-2019-554",
                event_date="2019-03-22",
                survey_number="42/2",
                extent_text="2400 sq.ft",
                consideration_inr=1650000,
                ocr_confidence=0.82,
                verification_status="discrepancy_flagged",
                discrepancy_note="Illustrative overlapping conveyance record for risk-checker demonstration.",
                sort_order=2,
            ),
            OwnershipEvent(
                land_project_id=proj.id,
                transferor_name="Demo Seller X",
                transferee_name="Proposed Buyer Z (Sample)",
                document_type="Proposed Sale Deed Draft",
                registration_no="DRAFT-UNREGISTERED",
                event_date="2026-12-01",
                survey_number="42/2",
                extent_text="2400 sq.ft",
                consideration_inr=2800000,
                ocr_confidence=0.95,
                verification_status="pending_official_check",
                sort_order=3,
            ),
        ]
        for ev in events:
            db.add(ev)
        db.commit()

        # Run real risk engine against the demo data
        checklist = db.query(LandChecklistItem).filter(LandChecklistItem.land_project_id == proj.id).all()
        docs = db.query(Document).filter(Document.land_project_id == proj.id).all()
        evs = db.query(OwnershipEvent).filter(OwnershipEvent.land_project_id == proj.id).all()
        for f in run_multiple_sale_and_risk_analysis(proj, docs, evs, checklist):
            db.add(LandRiskFlag(land_project_id=proj.id, **f))
        db.add(Notification(
            user_id=buyer.id,
            category="land_checklist",
            title="[DEMO] Missing GDA & EC Verification Records",
            message="Complete official checks on Bhoomi, Kaveri 2.0, and GDA before paying any advance for Demo Plot #42.",
            due_date=None,
            is_verified_deadline=False,
        ))
        db.commit()

    # 5. Seed one illustrative Govt Court Order (restricted workspace)
    govt_officer = user_map["govt_legal_officer"]
    if db.query(GovtCourtOrder).count() == 0:
        order = GovtCourtOrder(
            uploaded_by=govt_officer.id,
            authority_name="Bangalore Development Authority (DEMO / Illustrative)",
            court_name="High Court of Karnataka (Illustrative Sample)",
            case_number="WP-DEMO-2026-0001",
            order_date="2026-11-15",
            summary="Illustrative court order record demonstrating clause-level obligation tracking, legal-cell verification, and audit logging. NOT a live court order.",
            raw_text="[Page 1]\n1. The respondent authority is directed to consider the petitioner's representation regarding survey demarcation and submit a compliance report within 8 weeks.\n\n2. Legal Cell shall file a status affidavit verifying notification dates before the next date.",
            status="pending_legal_verification",
            is_demo=True,
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        db.add(GovtOrderObligation(
            order_id=order.id,
            page_number=1,
            paragraph_ref="Para 1",
            source_excerpt="The respondent authority is directed to consider the petitioner's representation regarding survey demarcation and submit a compliance report within 8 weeks.",
            extraction_reason="Matched directive phrase 'directed to' and 'compliance report' (timeline text '8 weeks' — legal cell must compute exact due date).",
            obligation_text="Consider representation regarding survey demarcation and prepare compliance report.",
            proposed_dept="Survey & Town Planning Wing",
            assigned_officer="Demo Nodal Officer",
            due_date=None,
            compliance_status="pending_verification",
            risk_level="amber",
            escalation_level="standard",
            evidence_notes_json=[],
        ))
        db.add(GovtOrderObligation(
            order_id=order.id,
            page_number=1,
            paragraph_ref="Para 2",
            source_excerpt="Legal Cell shall file a status affidavit verifying notification dates before the next date.",
            extraction_reason="Matched directive phrase 'shall file' and 'status affidavit'.",
            obligation_text="Prepare and verify status affidavit covering notification dates.",
            proposed_dept="Legal Cell",
            assigned_officer="Demo Legal Cell Officer",
            due_date=None,
            compliance_status="pending_verification",
            risk_level="red",
            escalation_level="high_priority",
            evidence_notes_json=[],
        ))
        db.commit()

    # 6. Seed Legal Update Log
    if db.query(LegalUpdate).count() == 0:
        db.add(LegalUpdate(
            act_or_topic="BNS / BNSS / BSA 2023 Commencement",
            summary="Curated seed entries reflect the Bharatiya Nyaya Sanhita, Bharatiya Nagarik Suraksha Sanhita, and Bharatiya Sakshya Adhiniyam (commenced 1 July 2024). Verify latest amendments on India Code.",
            effective_date="2024-07-01",
            source_url="https://www.indiacode.nic.in/",
            status="reviewed",
        ))
        db.add(LegalUpdate(
            act_or_topic="Karnataka Land Records & Registration",
            summary="KLR Act 1964, Registration Act 1908, and KTCP Act 1961 reference entries checked against official DPAL/India Code links on " + LAST_CHECKED_DATE,
            effective_date=LAST_CHECKED_DATE,
            source_url="https://dpal.karnataka.gov.in/",
            status="reviewed",
        ))
        db.commit()
