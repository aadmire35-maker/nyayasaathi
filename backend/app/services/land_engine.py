"""Karnataka Land Due Diligence Engine: adaptive checklists, buyer journey,
multiple-sale/conflict detection, GDA checks, and transparent status report."""

from __future__ import annotations

import re
from typing import Any

from ..models import Document, LandChecklistItem, LandProject, LandRiskFlag, OwnershipEvent

COMMON_CORE_DOCS = [
    ("parent_deed", "Parent / Mother Deeds (30+ yrs chain)", "Core Title & Revenue", "Establishes historical ownership link before current deed."),
    ("sale_deed", "Previous & Proposed Sale Deeds", "Core Title & Revenue", "Confirms transfer terms, schedules, extent, and parties."),
    ("encumbrance_certificate", "Encumbrance Certificate (EC - Form 15/16)", "Registration & Charges", "Checks registered mortgages, prior sales, and releases."),
    ("tax_receipt", "Tax-Paid Receipts", "Local Authority", "Checks ongoing revenue/municipal tax compliance."),
]


def build_adaptive_checklist(property_type: str) -> list[dict[str, Any]]:
    items = [
        {"doc_type": dt, "label": lbl, "category": cat, "reason": rsn, "is_recommended": True}
        for dt, lbl, cat, rsn in COMMON_CORE_DOCS
    ]
    pt = (property_type or "agricultural").lower()
    if pt == "agricultural":
        items += [
            {"doc_type": "rtc_pahani", "label": "Current & Historical RTC / Pahani", "category": "Core Title & Revenue", "reason": "Checks Col. 9 recorded holder and Col. 11 liabilities/stays.", "is_recommended": True},
            {"doc_type": "mutation_extract", "label": "Mutation Register Extract & Status", "category": "Core Title & Revenue", "reason": "Verifies reason and approval status behind RTC changes.", "is_recommended": True},
            {"doc_type": "survey_sketch", "label": "Survey Sketch (11E / Mojini)", "category": "Survey & Boundaries", "reason": "Verifies shape, subdivision, and access road.", "is_recommended": True},
            {"doc_type": "tippani", "label": "Tippani & Akarband", "category": "Survey & Boundaries", "reason": "Checks baseline survey geometry and A/B-kharab extent.", "is_recommended": True},
            {"doc_type": "hissa_phodi", "label": "Hissa / Phodi Records (if subdivided)", "category": "Survey & Boundaries", "reason": "Confirms whether joint survey number is legally split.", "is_recommended": False},
            {"doc_type": "partition_deed", "label": "Partition / Gift / Inheritance Docs (if applicable)", "category": "Authority & Family", "reason": "Checks co-owner and heir consents.", "is_recommended": False},
            {"doc_type": "acquisition_doc", "label": "Acquisition / Notification Check", "category": "Litigation & Restrictions", "reason": "Rules out preliminary/final land acquisition notices.", "is_recommended": True},
            {"doc_type": "court_order", "label": "Court Orders / Stay / Dispute Records (if any)", "category": "Litigation & Restrictions", "reason": "Flags injunctions or ongoing litigation.", "is_recommended": False},
            {"doc_type": "power_of_attorney", "label": "Power of Attorney (if seller is agent)", "category": "Authority & Family", "reason": "Checks scope, registration, and non-revocation.", "is_recommended": False},
        ]
    elif pt == "converted":
        items += [
            {"doc_type": "land_conversion", "label": "DC Land Conversion Order (Sec 95 KLR)", "category": "Approvals & Land Use", "reason": "Confirms valid agricultural-to-non-agricultural conversion.", "is_recommended": True},
            {"doc_type": "rtc_pahani", "label": "RTC / Pahani (Pre- and Post-conversion)", "category": "Core Title & Revenue", "reason": "Checks survey, kharab, and conversion remark.", "is_recommended": True},
            {"doc_type": "mutation_extract", "label": "Mutation Extract", "category": "Core Title & Revenue", "reason": "Confirms mutation of conversion/transfers.", "is_recommended": True},
            {"doc_type": "survey_sketch", "label": "Survey Sketch & Akarband", "category": "Survey & Boundaries", "reason": "Matches converted extent against total surveyed area.", "is_recommended": True},
            {"doc_type": "khata", "label": "Khata / e-Swathu Extract (where applicable)", "category": "Local Authority", "reason": "Checks local authority assessment status.", "is_recommended": False},
            {"doc_type": "acquisition_doc", "label": "Acquisition & Land-Use Restriction Check", "category": "Litigation & Restrictions", "reason": "Confirms master-plan / road-widening / acquisition checks.", "is_recommended": True},
        ]
    elif pt in ("residential_plot", "commercial"):
        items += [
            {"doc_type": "layout_approval", "label": "Approved Layout Plan & Release Order", "category": "Approvals & Land Use", "reason": "Confirms plot exists and is released for sale.", "is_recommended": True},
            {"doc_type": "khata", "label": "Khata Certificate & Extract / e-Swathu", "category": "Local Authority", "reason": "Checks PID, dimensions, and A/B classification.", "is_recommended": True},
            {"doc_type": "land_conversion", "label": "Land Conversion Order (if former agri land)", "category": "Approvals & Land Use", "reason": "Required if plot originated from agricultural land.", "is_recommended": True},
            {"doc_type": "possession_certificate", "label": "Plot Allotment / Possession Doc (if allotted)", "category": "Local Authority", "reason": "Applicable for authority-allotted sites.", "is_recommended": False},
            {"doc_type": "building_plan_oc", "label": "Building Plan / OC (if built structure)", "category": "Approvals & Land Use", "reason": "Checks sanctioned floors and deviations.", "is_recommended": False},
        ]
    elif pt == "gda_layout":
        items += [
            {"doc_type": "gda_layout", "label": "GDA Layout Approval & Approved Map", "category": "GDA Verification", "reason": "Verifies plot dimensions and references in GDA plan.", "is_recommended": True},
            {"doc_type": "possession_certificate", "label": "GDA Allotment / Possession Document (if applicable)", "category": "GDA Verification", "reason": "Links plot allotment and lease-cum-sale compliance.", "is_recommended": True},
            {"doc_type": "land_conversion", "label": "Land Conversion & Land-Use Documents", "category": "Approvals & Land Use", "reason": "Confirms non-agricultural land-use permission.", "is_recommended": True},
            {"doc_type": "khata", "label": "Khata / Property Records", "category": "Local Authority", "reason": "Cross-checks PID and tax assessment.", "is_recommended": True},
            {"doc_type": "mortgage_release", "label": "Mortgage Release / NOC (if any prior loan)", "category": "Registration & Charges", "reason": "Confirms discharge of any registered charge.", "is_recommended": False},
        ]
    elif pt == "apartment":
        items += [
            {"doc_type": "building_plan_oc", "label": "Approved Building Plan & Occupancy/Completion Cert", "category": "Approvals & Land Use", "reason": "Verifies sanctioned structure and OC compliance.", "is_recommended": True},
            {"doc_type": "khata", "label": "Khata / Unit Property ID & UDS Check", "category": "Local Authority", "reason": "Confirms undivided share (UDS) and tax ID.", "is_recommended": True},
            {"doc_type": "mortgage_release", "label": "Developer Mortgage Release / Lender NOC", "category": "Registration & Charges", "reason": "Rules out project-level charge on the apartment.", "is_recommended": True},
            {"doc_type": "layout_approval", "label": "RERA Karnataka Registration / Completion Info", "category": "Approvals & Land Use", "reason": "Checks statutory project disclosures where applicable.", "is_recommended": False},
        ]
    else:
        items += [
            {"doc_type": "rtc_pahani", "label": "RTC / Khata (as applicable)", "category": "Core Title & Revenue", "reason": "Depends on rural vs urban classification.", "is_recommended": True},
            {"doc_type": "survey_sketch", "label": "Survey / Site Sketch", "category": "Survey & Boundaries", "reason": "Confirms physical location and dimensions.", "is_recommended": False},
        ]
    return items


def build_default_journey() -> list[dict[str, Any]]:
    steps = [
        ("before", 1, "Identify exact property (District, Village, Survey/Hissa/Plot)"),
        ("before", 2, "Visit land physically & compare with maps / Dishaank"),
        ("before", 3, "Collect seller identity & authority documents"),
        ("before", 4, "Obtain parent deeds & 30+ year title chain"),
        ("before", 5, "Obtain current & historical RTC / mutation records"),
        ("before", 6, "Obtain Encumbrance Certificate (EC) from Kaveri / SRO"),
        ("before", 7, "Check mortgages, charges, attachments & releases"),
        ("before", 8, "Check court disputes & acquisition notifications"),
        ("before", 9, "Verify conversion, land-use & layout/GDA approvals"),
        ("before", 10, "Cross-compare boundaries, extent & survey details"),
        ("before", 11, "Obtain independent advocate's written title opinion"),
        ("agreement", 12, "Draft sale agreement with refund/default & traceable payment terms"),
        ("registration", 13, "Pay current applicable stamp duty & registration charges"),
        ("registration", 14, "Execute & register sale deed at Sub-Registrar Office"),
        ("post", 15, "Apply for mutation / khata transfer & verify updated RTC"),
        ("post", 16, "Update local tax/utilities & secure certified copies"),
    ]
    return [{"stage": s, "order": o, "title": t, "status": "pending"} for s, o, t in steps]


def _norm(val: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(val or "").lower())


def run_multiple_sale_and_risk_analysis(
    project: LandProject,
    docs: list[Document],
    events: list[OwnershipEvent],
    checklist: list[LandChecklistItem],
) -> list[dict[str, Any]]:
    """Transparent, evidence-cited due diligence analysis.
    Uses Green / Amber / Red / Grey severity — NEVER claims 100% safe or fraud."""

    flags: list[dict[str, Any]] = []

    def add(severity: str, category: str, status_label: str, title: str, explanation: str, source_docs: list[str], action: str):
        flags.append({
            "severity": severity,
            "category": category,
            "status_label": status_label,
            "title": title,
            "explanation": explanation,
            "source_docs_json": source_docs,
            "recommended_action": action,
        })

    if not docs and not events:
        add(
            "grey",
            "Data Availability",
            "Official verification pending",
            "No documents or title events uploaded yet",
            "Automated cross-verification requires uploaded documents (RTC, EC, Sale Deeds, Mutation, Layout approvals) or manually entered ownership timeline events.",
            [],
            "Upload available documents using the checklist, then re-run this check.",
        )
        return flags

    # 1. Missing recommended documents
    uploaded_types = {d.user_doc_type or d.detected_doc_type for d in docs}
    missing = [c.label for c in checklist if c.is_recommended and c.status == "pending" and c.doc_type not in uploaded_types]
    if missing:
        add(
            "amber",
            "Missing Documents",
            "Official verification pending",
            f"{len(missing)} recommended document(s) still missing",
            "Missing key records: " + "; ".join(missing[:6]) + (f" (+{len(missing) - 6} more)" if len(missing) > 6 else ""),
            [],
            "Obtain certified copies from official portals (Bhoomi / Kaveri / GDA / local body) and upload them.",
        )
    else:
        add(
            "green",
            "Document Coverage",
            "No discrepancy detected in uploaded documents",
            "Recommended checklist items uploaded",
            "All recommended document categories have at least one uploaded entry. Uploaded files still require official authenticity verification.",
            [d.original_filename for d in docs[:5]],
            "Proceed to advocate review and official portal confirmation.",
        )

    # 2. Survey number mismatch across project & uploaded documents
    proj_sy = _norm(project.survey_number)
    survey_vals: dict[str, list[str]] = {}
    for d in docs:
        sv = (d.extracted_fields or {}).get("survey_number")
        if sv:
            survey_vals.setdefault(_norm(sv), []).append(f"{d.original_filename} ('{sv}')")
    if proj_sy and len(survey_vals) > 0:
        for k, refs in survey_vals.items():
            if k != proj_sy:
                add(
                    "red",
                    "Survey Number Conflict",
                    "Information mismatch found",
                    "Survey number differs from project profile",
                    f"Project lists survey '{project.survey_number}', while uploaded document(s) reference a different survey number: {', '.join(refs)}.",
                    refs,
                    "Verify exact survey/hissa number on Bhoomi, Mojini, and certified deeds before paying any advance.",
                )
    if len(survey_vals) > 1:
        all_refs = [r for vals in survey_vals.values() for r in vals]
        add(
            "red",
            "Multiple Survey Numbers",
            "Information mismatch found",
            "Uploaded documents reference multiple distinct survey numbers",
            "Different survey numbers were extracted across your files: " + " | ".join(all_refs[:6]),
            all_refs[:6],
            "Confirm whether this is a consolidated plot or an incorrect/unrelated deed attached to the file.",
        )

    # 3. Seller name consistency check
    proj_seller = _norm(project.seller_name)
    if proj_seller:
        rtc_docs = [d for d in docs if (d.user_doc_type or d.detected_doc_type) in ("rtc_pahani", "khata")]
        mismatched_rtc = []
        for d in rtc_docs:
            holder = (d.extracted_fields or {}).get("vendor_or_seller") or (d.extracted_fields or {}).get("vendee_or_buyer")
            if holder and proj_seller not in _norm(holder) and _norm(holder) not in proj_seller:
                mismatched_rtc.append(f"{d.original_filename} (recorded: '{holder}')")
        if mismatched_rtc:
            add(
                "red",
                "Seller Identity & Ownership",
                "Information mismatch found",
                "Seller name differs from uploaded revenue/khata record",
                f"Proposed seller '{project.seller_name}' does not match extracted name in: {', '.join(mismatched_rtc)}. Note: revenue records alone do not prove title, but discrepancies must be explained.",
                mismatched_rtc,
                "Request mutation extract, inheritance/partition deeds, or advocate verification of seller's authority.",
            )
        if events:
            latest = sorted(events, key=lambda e: (e.event_date or "", e.sort_order))[-1]
            if _norm(latest.transferee_name) and proj_seller not in _norm(latest.transferee_name) and _norm(latest.transferee_name) not in proj_seller:
                add(
                    "red",
                    "Title Chain Endpoint",
                    "Missing ownership link",
                    "Latest ownership timeline holder differs from proposed seller",
                    f"Latest event transferee is '{latest.transferee_name}' ({latest.document_type}, {latest.event_date or 'date unknown'}), while proposed seller is '{project.seller_name}'.",
                    [latest.registration_no or latest.document_type],
                    "Ask the seller for the connecting transfer, gift, partition, release, or succession document.",
                )

    # 4. Multiple-sale / duplicate transfer detection on ownership events & sale deeds
    sale_events = [e for e in events if "sale" in (e.document_type or "").lower() or "gift" in (e.document_type or "").lower()]
    by_transferor_survey: dict[tuple[str, str], list[OwnershipEvent]] = {}
    for ev in sale_events:
        key = (_norm(ev.transferor_name), _norm(ev.survey_number or project.survey_number))
        if key[0] and key[1]:
            by_transferor_survey.setdefault(key, []).append(ev)

    duplicate_found = False
    for (tr, sy), ev_list in by_transferor_survey.items():
        unique_buyers = {_norm(e.transferee_name) for e in ev_list if e.transferee_name}
        if len(ev_list) > 1 and len(unique_buyers) > 1:
            duplicate_found = True
            desc = "; ".join(
                f"{e.document_type} on {e.event_date or 'undated'} ({e.registration_no or 'no reg no'}) → {e.transferee_name} [{e.extent_text or 'extent N/A'}]"
                for e in ev_list
            )
            add(
                "red",
                "Multiple-Sale Risk",
                "Possible overlapping transaction",
                "Possible duplicate-sale risk detected (same transferor & survey)",
                f"The same transferor appears to have executed multiple transfers for survey/parcel '{sy}' to different transferees: {desc}. This is a review flag — NOT a finding of fraud. Confirm whether separate non-overlapping extents/plots were sold.",
                [e.registration_no or e.document_type for e in ev_list],
                "Obtain certified copies of both deeds, full EC, and an approved survey sketch; consult an advocate immediately before any payment.",
            )

    sale_docs = [d for d in docs if (d.user_doc_type or d.detected_doc_type) == "sale_deed"]
    if len(sale_docs) > 1 and not duplicate_found:
        reg_nos = [((d.extracted_fields or {}).get("registration_no") or d.original_filename) for d in sale_docs]
        add(
            "amber",
            "Multiple Sale Deeds",
            "Advocate review required",
            f"{len(sale_docs)} sale deeds uploaded — verify sequential vs overlapping",
            "Multiple sale deeds are attached to this property file: " + ", ".join(reg_nos[:6]) + ". Confirm they form a sequential chain (A→B→C) or distinct subdivisions rather than conflicting sales of the same extent.",
            [d.original_filename for d in sale_docs],
            "Plot each deed on the Ownership Timeline and compare extents and four-side boundaries.",
        )

    # 5. Chain gap check (transferor of next event != transferee of previous event)
    if len(events) >= 2:
        ordered = sorted(events, key=lambda e: (e.event_date or "9999", e.sort_order))
        for prev, curr in zip(ordered, ordered[1:]):
            if curr.transferor_name and prev.transferee_name:
                if _norm(curr.transferor_name) not in _norm(prev.transferee_name) and _norm(prev.transferee_name) not in _norm(curr.transferor_name):
                    add(
                        "amber",
                        "Title Chain Continuity",
                        "Missing ownership link",
                        "Possible gap in chronological ownership chain",
                        f"Event '{prev.document_type}' ({prev.event_date or 'undated'}) transferred to '{prev.transferee_name}', but the next event '{curr.document_type}' ({curr.event_date or 'undated'}) was transferred by '{curr.transferor_name}'.",
                        [prev.registration_no or prev.document_type, curr.registration_no or curr.document_type],
                        "Verify whether an intervening deed, partition, release, or inheritance document is missing.",
                    )

    # 6. Extent mismatch across docs
    extents = [(d.original_filename, (d.extracted_fields or {}).get("extent")) for d in docs if (d.extracted_fields or {}).get("extent")]
    if len({_norm(e[1]) for e in extents}) > 1:
        add(
            "amber",
            "Extent Consistency",
            "Information mismatch found",
            "Property extent differs across uploaded documents",
            "Extracted extents: " + " | ".join(f"{fn}: '{ex}'" for fn, ex in extents[:6]),
            [fn for fn, _ in extents[:6]],
            "Confirm unit conversions (acre/gunta/sq.ft) and verify whether part of the land was previously sold or acquired.",
        )

    # 7. POA / Mortgage / Court / Acquisition review flags
    for doc_type, cat, sev, label, msg, act in [
        ("power_of_attorney", "Authority (POA)", "amber", "Third-party interest needs checking", "Power of Attorney detected — verify scope, registration, principal's survival, and non-revocation.", "Ensure the principal's current consent and consult an advocate before executing via POA."),
        ("court_order", "Litigation", "red", "Third-party interest needs checking", "Court order / litigation record uploaded — verify stay, appeal, or decree impact.", "Check certified order status on eCourts and obtain advocate review."),
        ("acquisition_doc", "Acquisition", "red", "Third-party interest needs checking", "Land acquisition document uploaded — verify preliminary/final notification & award status.", "Confirm exact survey/hissa coverage with SLAO / Gazette / authority."),
        ("mortgage_release", "Encumbrance", "amber", "Official verification pending", "Mortgage/NOC document uploaded — verify registered discharge appears in the latest EC.", "Match lender discharge deed registration number against Kaveri EC."),
    ]:
        matched = [d.original_filename for d in docs if (d.user_doc_type or d.detected_doc_type) == doc_type]
        if matched:
            add(sev, cat, label, f"{cat} document present — review required", msg, matched, act)

    # 8. Always remind about EC & Official Source verification limitations
    add(
        "grey",
        "Official Portal Status",
        "Official verification pending",
        "Live Bhoomi / Kaveri / eCourts / GDA APIs not connected",
        "This analysis reflects ONLY user-uploaded documents and entered timeline events. A clean internal report or clean EC does NOT guarantee absence of unregistered claims, disputes, or acquisition notifications.",
        [],
        "Verify certified records directly on Bhoomi, Kaveri 2.0, Dishaank, eCourts, and (if applicable) GDA before transacting.",
    )
    return flags


def compute_buyer_readiness(checklist: list[LandChecklistItem], risk_flags: list[LandRiskFlag]) -> dict[str, Any]:
    recommended = [c for c in checklist if c.is_recommended]
    total = len(recommended) or 1
    completed = sum(1 for c in recommended if c.status in ("uploaded", "verified", "not_applicable"))
    pct = round((completed / total) * 100)
    red_count = sum(1 for f in risk_flags if f.severity == "red")
    amber_count = sum(1 for f in risk_flags if f.severity == "amber")
    green_count = sum(1 for f in risk_flags if f.severity == "green")
    grey_count = sum(1 for f in risk_flags if f.severity == "grey")

    if red_count > 0:
        overall = "red"
        overall_label = "Material Discrepancy / Review Required"
    elif amber_count > 0 or pct < 80:
        overall = "amber"
        overall_label = "Incomplete / Verification Required"
    elif completed == total and len(risk_flags) > 0:
        overall = "amber"
        overall_label = "Consistent Uploads — Official & Advocate Verification Still Pending"
    else:
        overall = "grey"
        overall_label = "Not Yet Assessed"

    return {
        "checklist_completion_pct": pct,
        "recommended_total": len(recommended),
        "recommended_done": completed,
        "counts": {"red": red_count, "amber": amber_count, "green": green_count, "grey": grey_count},
        "overall_status": overall,
        "overall_label": overall_label,
        "disclaimer": "Checklist readiness score indicates preparation progress only — NEVER a guarantee of clear title or safety.",
    }
