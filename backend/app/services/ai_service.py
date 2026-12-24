"""AI Digital Advocate, Draft Generator, 6-Role Educational Courtroom Simulation,
and Explainable Court-Order Obligation Extractor — powered by Google Gemini API
grounded in NyayaSaathi's local versioned LawProvision database."""

from __future__ import annotations

import re
from typing import Any, Optional

import requests
from sqlalchemy.orm import Session

from ..config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_PROVIDER
from ..models import LawProvision
from .gemini_client import gemini_generate_text, is_gemini_enabled, parse_json_safely


def _tokenize(text: str) -> set[str]:
    return {
        t for t in re.findall(r"[a-z0-9]{3,}", text.lower())
        if t not in {"the", "and", "for", "with", "that", "this", "from", "have", "want", "not", "are", "you", "can", "about", "what", "how", "hello", "help", "please", "tell", "need"}
    }


def retrieve_relevant_laws(db: Session, query: str, limit: int = 4) -> list[LawProvision]:
    tokens = _tokenize(query)
    all_laws = db.query(LawProvision).all()
    if not tokens:
        return []
    scored = []
    for law in all_laws:
        hay = f"{law.act_name} {law.section_number} {law.title} {law.category} {law.keywords or ''} {law.simple_en}".lower()
        score = sum(3 if t in (law.keywords or "").lower() else (2 if t in law.title.lower() else (1 if t in hay else 0)) for t in tokens)
        if score > 0:
            scored.append((score, law))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [x[1] for x in scored[:limit]]


def _call_external_llm(question: str, language: str, laws_payload: list[dict], history: Optional[list[dict]] = None) -> Optional[str]:
    if not LLM_API_KEY or LLM_PROVIDER in ("", "none"):
        return None

    lang_name = {"kn": "Kannada (ಕನ್ನಡ)", "hi": "Hindi (हिन्दी)"}.get(language, "English")
    law_context = "\n".join(
        f"- {l['act_name']} ({l['section_number']} - {l['title']}): {l['statutory_text']} | Source: {l['source_url']} (checked {l['last_verified_date']})"
        for l in laws_payload
    ) or "(No exact local KB section matched — remind the user to verify current authoritative Indian/Karnataka statutes.)"

    system_prompt = (
        "You are NyayaSaathi, a careful, empathetic Karnataka-focused legal information assistant (India). "
        f"Respond clearly in {lang_name}. "
        "Rules: "
        "(1) Treat user statements strictly as alleged/reported facts — never declare anyone guilty. "
        "(2) Do NOT guarantee case outcomes or predict fixed sentences. "
        "(3) Cite authoritative provisions clearly (preferring the retrieved KB context; explicitly note uncertainty if unsure). "
        "(4) For violence, sexual offences, robbery, or immediate danger, prioritize safety and medical care (112) first. "
        "(5) Give concise, practical, lawful next steps and relevant authorities/documents."
        f"\n\nRetrieved Verified KB Provisions:\n{law_context}"
    )

    if is_gemini_enabled():
        return gemini_generate_text(
            question,
            system_instruction=system_prompt,
            history=history,
            temperature=0.25,
            timeout=40,
        )

    if LLM_PROVIDER in ("openai", "groq"):
        base_url = LLM_BASE_URL or ("https://api.groq.com/openai/v1" if LLM_PROVIDER == "groq" else "https://api.openai.com/v1")
        model = LLM_MODEL or ("llama-3.3-70b-versatile" if LLM_PROVIDER == "groq" else "gpt-4o-mini")
        msgs = [{"role": "system", "content": system_prompt}]
        for h in (history or [])[-6:]:
            msgs.append({"role": h.get("role", "user"), "content": str(h.get("content", ""))[:1200]})
        msgs.append({"role": "user", "content": question})
        try:
            resp = requests.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {LLM_API_KEY}", "Content-Type": "application/json"},
                json={"model": model, "messages": msgs, "temperature": 0.25},
                timeout=30,
            )
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception:
            return None
    return None


def answer_legal_question(db: Session, question: str, language: str = "en", history: Optional[list[dict]] = None) -> dict[str, Any]:
    q_clean = question.strip()
    q_low = q_clean.lower()
    is_greeting = bool(re.match(r"^(hi|hello|hey|namaste|namaskara|good\s+(morning|afternoon|evening)|ನಮಸ್ಕಾರ|नमस्ते)[!. ]*$", q_low))

    retrieval_query = q_clean
    if history and len(q_clean.split()) < 6:
        prev_user = " ".join(m.get("content", "") for m in history[-4:] if m.get("role") == "user")
        retrieval_query = f"{prev_user} {q_clean}"

    matched = [] if is_greeting else retrieve_relevant_laws(db, retrieval_query, limit=4)

    is_emergency = any(k in q_low for k in ["murder", "kill", "assault", "rape", "sexual", "robbery", "beating", "weapon", "suicide", "immediate danger", "threatening me now"])
    is_land = any(k in retrieval_query.lower() for k in ["land", "plot", "rtc", "pahani", "survey", "same land", "two people", "double sale", "twice", "gda", "khata", "sale deed", "agricultural", "converted", "property", "bhoomi", "ec", "encumbrance"])
    is_student = any(k in retrieval_query.lower() for k in ["ragging", "college", "hostel", "university", "bullying", "exam", "student", "professor"])
    is_protest = any(k in retrieval_query.lower() for k in ["protest", "strike", "rally", "demonstration", "road block", "police direction"])
    is_notice = any(k in retrieval_query.lower() for k in ["court notice", "summons", "warrant", "legal notice"])
    is_police = any(k in retrieval_query.lower() for k in ["fir", "police complaint", "station", "theft", "stolen", "scam", "fraud", "cheat", "cyber"])

    laws_payload = []
    for law in matched:
        translated = law.simple_en if language == "en" else (law.simple_kn if language == "kn" else law.simple_hi)
        laws_payload.append({
            "id": law.id,
            "act_name": law.act_name,
            "section_number": law.section_number,
            "title": law.title,
            "statutory_text": law.statutory_text,
            "explanation": translated,
            "simple_en": law.simple_en,
            "cognizable_status": law.cognizable_status,
            "bailable_status": law.bailable_status,
            "punishment_range": law.punishment_range,
            "source_url": law.source_url,
            "last_verified_date": law.last_verified_date,
        })

    if is_greeting:
        greeting_reply = _call_external_llm(q_clean, language, [], history) if is_gemini_enabled() else None
        if not greeting_reply:
            greeting_map = {
                "kn": "ನಮಸ್ಕಾರ! ನಾನು ನ್ಯಾಯಸಾಥಿ AI ಡಿಜಿಟಲ್ ವಕೀಲ ಸಹಾಯಕ. ಭೂಮಿ ಪರಿಶೀಲನೆ, ಪೊಲೀಸ್ ದೂರು (FIR), ವಿದ್ಯಾರ್ಥಿ ಹಕ್ಕುಗಳು ಅಥವಾ ಕಾನೂನು ಪ್ರಶ್ನೆಗಳನ್ನು ಕೇಳಿ.",
                "hi": "नमस्ते! मैं न्यायसाथी AI डिजिटल अधिवक्ता सहायक हूँ। भूमि सत्यापन, पुलिस शिकायत (FIR), छात्र अधिकार या कानूनी प्रश्न पूछें।",
                "en": "Hello! I'm NyayaSaathi's Gemini-powered Digital Advocate assistant for Karnataka. Describe your situation — land verification, duplicate-sale concern, FIR/police complaint, cyber scam, court notice, student grievance, or rights.",
            }
            greeting_reply = greeting_map.get(language, greeting_map["en"])
        return {
            "answer_text": greeting_reply,
            "language": language,
            "is_emergency": False,
            "allegation_notice": "Guidance is informational and grounded in curated Karnataka & Indian statutes.",
            "relevant_laws": [],
            "follow_up_questions": [
                "Are you checking a Karnataka property/plot before buying?",
                "Do you need help organizing a complaint or evidence for an incident?",
                "Would you like to understand a specific BNS/BNSS/Constitution provision?",
            ],
            "authorities": [],
            "documents_required": [],
            "next_steps": ["Ask your question above in English, Kannada, or Hindi."],
            "deadlines_note": "",
            "rag_mode": f"gemini_{LLM_MODEL or '2.5-flash'}" if is_gemini_enabled() else "local_verified_kb_retrieval",
            "offer_handoff": False,
        }

    # Structured guidance defaults
    follow_ups = ["When and in which Karnataka district/city did this happen?", "What documents, messages, receipts, or witnesses do you currently have?", "Have you already sent any written complaint or notice?"]
    authorities = ["Jurisdictional Police Station / District Court", "District Legal Services Authority (DLSA)", "Independent Human Advocate"]
    docs_needed = ["Written chronological timeline", "Relevant notices, agreements, receipts, or messages", "Identity proof & witness details"]
    deadlines_note = "Deadlines depend strictly on the statute, court notice date, and facts. Verify exact dates with an advocate."

    if is_land:
        follow_ups = ["What are the District, Taluk, Village, Survey/Hissa or Plot number?", "Was any advance paid or sale agreement/deed registered?", "Is the land agricultural, DC-converted, a GDA/BDA/DTCP layout plot, or an apartment?"]
        authorities = ["Sub-Registrar Office / Kaveri 2.0", "Revenue Dept. / Bhoomi / Nadakacheri", "Planning Authority (e.g., GDA)", "Civil Court / Police (where initial deception is alleged)"]
        docs_needed = ["Parent deeds & registered sale deeds (30+ yrs)", "Current & historical RTC / Pahani", "Mutation extracts & 30-year EC (Form 15/16)", "Survey sketch / conversion / layout approval"]
        next_steps = ["Pause any advance payment until verification is complete.", "Create a Land Purchase Verification File and upload RTC, EC, Sale Deeds, Mutation & Survey Sketch.", "Run the Ownership Chain Visualizer and Multiple-Sale Conflict Checker.", "Verify certified copies on Bhoomi, Kaveri 2.0, Dishaank & eCourts; get a written advocate opinion."]
    elif is_student:
        follow_ups = ["Are you physically safe on campus/hostel?", "Have you already reported this to the Anti-Ragging Committee / ICC / Grievance Cell?", "Would you like to save a confidential private draft?"]
        authorities = ["College Anti-Ragging Committee / SGRC / ICC", "University Ombudsperson / Registrar", "UGC Anti-Ragging mechanism", "Police (for threats, assault, or criminal conduct)"]
        docs_needed = ["Confidential incident diary", "Timestamped screenshots/messages", "Medical records (if injured)", "Prior complaint receipts"]
        next_steps = ["Ensure personal safety first.", "Preserve original messages/emails.", "Save a confidential draft in Student Rights.", "Escalate to University Ombudsperson / UGC / Police if institution fails to act."]
    elif is_protest:
        follow_ups = ["Was advance intimation/permission sought?", "Have police issued any written direction or order?"]
        authorities = ["Jurisdictional Police / Executive Magistrate", "Karnataka SHRC", "High Court of Karnataka (Art 226)"]
        docs_needed = ["Written permission/rejection letters", "Notices/orders", "Timestamped photos/videos (if lawful)"]
        next_steps = ["Keep assembly peaceful and unarmed.", "Avoid blocking emergency lanes.", "Use written representations, SHRC, or High Court remedies."]
    elif is_notice:
        follow_ups = ["What date is printed on the notice and when is the reply/appearance deadline?", "Which court or authority sent it?"]
        authorities = ["Issuing Court Registry / Tribunal", "Independent Human Advocate"]
        docs_needed = ["Complete notice copy + postal envelope", "Prior correspondence/agreements"]
        deadlines_note = "CRITICAL: Notices often carry strict response deadlines printed inside. Upload it to Documents and consult an advocate promptly."
        next_steps = ["Do not ignore the notice.", "Preserve the envelope & stamp date.", "Consult an advocate well before the reply/hearing date."]
    elif is_police:
        next_steps = ["Write facts chronologically (separate witnessed facts from assumptions).", "Under BNSS Sec 173, report cognizable offences (Zero FIR applies) and request a free copy.", "Preserve original messages, bank UTRs, receipts, medical records & CCTV.", "Alert your bank immediately for cyber financial fraud."]
    else:
        next_steps = ["Organize all facts and records in a Case & Evidence workspace.", "Review cited statutory provisions via official source links.", "Prepare a draft summary and review it with a qualified advocate."]

    llm_reply = _call_external_llm(q_clean, language, laws_payload, history)
    if llm_reply:
        return {
            "answer_text": llm_reply,
            "language": language,
            "is_emergency": is_emergency,
            "allegation_notice": "Facts supplied by user are treated strictly as unverified allegations/context pending evidence & judicial review.",
            "relevant_laws": laws_payload,
            "follow_up_questions": follow_ups,
            "authorities": authorities,
            "documents_required": docs_needed,
            "next_steps": next_steps,
            "deadlines_note": deadlines_note,
            "rag_mode": f"gemini_{LLM_MODEL or '2.5-flash'}_with_kb_rag" if is_gemini_enabled() else f"llm_{LLM_PROVIDER}_with_kb_rag",
            "offer_handoff": True,
        }

    # Fallback if external API temporarily unreachable
    lines = []
    if is_emergency:
        lines.append("⚠️ SAFETY FIRST: Call 112 / 108 and seek urgent medical care FIRST.")
    lines.append(f"Preliminary guidance for \"{q_clean[:140]}\" (local KB fallback — Gemini call did not respond):")
    if laws_payload:
        top = laws_payload[0]
        lines.append(f"Relevant provision: {top['act_name']} — {top['section_number']} ({top['title']}): {top['explanation']}")
    else:
        lines.append("No exact section match in local KB. Try rephrasing or consult a human advocate.")
    return {
        "answer_text": "\n\n".join(lines),
        "language": language,
        "is_emergency": is_emergency,
        "allegation_notice": "Facts supplied by user are treated strictly as unverified allegations/context pending evidence & judicial review.",
        "relevant_laws": laws_payload,
        "follow_up_questions": follow_ups,
        "authorities": authorities,
        "documents_required": docs_needed,
        "next_steps": next_steps,
        "deadlines_note": deadlines_note,
        "rag_mode": "local_verified_kb_fallback",
        "offer_handoff": True,
    }


def generate_consultation_draft(title: str, messages: list[dict]) -> str:
    user_notes = "\n".join(f"- {m['content']}" for m in messages if m.get("role") == "user")
    laws = []
    for m in messages:
        for lw in (m.get("structured_json") or {}).get("relevant_laws", []):
            ref = f"{lw.get('act_name')} ({lw.get('section_number')})"
            if ref not in laws:
                laws.append(ref)

    if is_gemini_enabled():
        prompt = (
            f"Prepare a clean, formal, ready-to-review DRAFT Legal Consultation Summary / Preliminary Representation for Karnataka, India.\n"
            f"Subject: {title}\n"
            f"User-reported statements (treat strictly as allegations, NOT proven facts):\n{user_notes}\n\n"
            f"Cited statutes from KB:\n{', '.join(laws) or 'To be confirmed by advocate'}\n\n"
            "Structure clearly with: Header marked 'DRAFT ONLY — REVIEW WITH A QUALIFIED ADVOCATE', "
            "1. Background / Chronology of Reported Facts, 2. Potentially Relevant Provisions, "
            "3. Lawful Relief / Action Requested, 4. Enclosures / Evidence Checklist, and 5. Disclaimer. "
            "Do NOT invent dates, names, amounts, or accuse anyone of proven guilt."
        )
        ai_draft = gemini_generate_text(prompt, temperature=0.2, timeout=40)
        if ai_draft:
            return ai_draft

    laws_block = "\n".join(f"- {l}" for l in laws) if laws else "- To be confirmed by Advocate / Official Act"
    return (
        f"DRAFT CONSULTATION SUMMARY / PRELIMINARY REPRESENTATION\n"
        f"Subject: {title}\n"
        f"Status: DRAFT ONLY — REVIEW WITH A QUALIFIED ADVOCATE BEFORE FILING\n"
        f"------------------------------------------------------------\n\n"
        f"1. STATEMENT OF ALLEGED / REPORTED FACTS:\n{user_notes or '- (Add details)'}\n\n"
        f"2. POTENTIALLY RELEVANT PROVISIONS:\n{laws_block}\n\n"
        f"3. RELIEF REQUESTED:\n   [ ] Acknowledge written representation   [ ] Conduct lawful inquiry\n\n"
        f"4. ENCLOSURES CHECKLIST:\n   [ ] Timeline   [ ] Documents / screenshots (originals preserved)   [ ] ID proof\n"
    )


def run_courtroom_simulation(db: Session, title: str, category: str, facts_text: str, evidence_notes: str = "") -> dict[str, Any]:
    laws = retrieve_relevant_laws(db, f"{category} {facts_text}", limit=4)
    law_refs = [f"{l.act_name} — {l.section_number}: {l.title}" for l in laws] or ["No direct match in curated KB — verify applicable Acts manually."]

    if is_gemini_enabled():
        prompt = (
            f"You are running an EDUCATIONAL 6-role legal simulation (NOT a real court, NOT a judgment, NEVER declare anyone guilty).\n"
            f"Hypothetical Case Title: {title}\nCategory: {category}\nFacts: {facts_text}\nEvidence notes: {evidence_notes or 'None'}\n"
            f"Retrieved KB laws: {'; '.join(law_refs)}\n\n"
            "Return valid JSON ONLY with this exact schema:\n"
            "{\n"
            '  "issues_identified": ["...", "...", "..."],\n'
            '  "roles": {\n'
            '    "citizen_applicant": { "label": "1. Citizen / Applicant", "output": "..." },\n'
            '    "advocate_side_a": { "label": "2. Advocate for Side A (Applicant/Claimant)", "output": "..." },\n'
            '    "advocate_side_b": { "label": "3. Advocate for Side B (Respondent/Defence)", "output": "..." },\n'
            '    "legal_research_assistant": { "label": "4. Legal Research Assistant", "output": "..." },\n'
            '    "evidence_reviewer": { "label": "5. Evidence Reviewer", "output": "..." },\n'
            '    "judicial_learning_assistant": { "label": "6. Judicial Learning Assistant", "output": "..." }\n'
            "  },\n"
            '  "neutral_summary": "..."\n'
            "}"
        )
        parsed = parse_json_safely(gemini_generate_text(prompt, temperature=0.3, json_mode=True, timeout=45))
        if isinstance(parsed, dict) and isinstance(parsed.get("roles"), dict) and len(parsed["roles"]) == 6:
            parsed["disclaimer"] = "EDUCATIONAL SIMULATION ONLY (Gemini-assisted) — NOT A REAL COURT, NOT A JUDGMENT, AND DOES NOT DECLARE ANYONE GUILTY."
            return parsed

    return {
        "disclaimer": "EDUCATIONAL SIMULATION ONLY — NOT A REAL COURT, NOT A JUDGMENT, AND DOES NOT DECLARE ANYONE GUILTY.",
        "issues_identified": [
            f"Whether the stated facts establish the legal ingredients under relevant {category} provisions.",
            "Whether documentary/electronic evidence satisfies admissibility rules (e.g., BSA Sec 63).",
            "Whether the matter is civil/regulatory, criminal, or involves parallel remedies.",
        ],
        "roles": {
            "citizen_applicant": {"label": "1. Citizen / Applicant", "output": f"Presents stated grievance in '{title}': {facts_text[:450]}"},
            "advocate_side_a": {"label": "2. Advocate for Side A (Applicant/Claimant)", "output": "Establishes chronology, statutory ingredients, harm suffered, and prima facie entitlement to lawful relief."},
            "advocate_side_b": {"label": "3. Advocate for Side B (Respondent/Defence)", "output": "Tests proof gaps, statutory exceptions, procedural defects, and civil-vs-criminal distinction."},
            "legal_research_assistant": {"label": "4. Legal Research Assistant", "output": "Provisions retrieved:\n• " + "\n• ".join(law_refs)},
            "evidence_reviewer": {"label": "5. Evidence Reviewer", "output": f"Submitted evidence notes: {evidence_notes or '(None entered)'}. Verify originals & BSA Sec 63 certificate."},
            "judicial_learning_assistant": {"label": "6. Judicial Learning Assistant", "output": "Courts weigh burden of proof, admissibility, exceptions, and proportionality. No outcome can be predicted here."},
        },
        "neutral_summary": "Neutral educational breakdown outlining arguments, counterarguments, research anchors, and evidence gaps.",
    }


def extract_court_order_obligations(raw_text: str) -> list[dict[str, Any]]:
    if not raw_text.strip():
        return []

    if is_gemini_enabled():
        prompt = (
            "Extract operative court directions/obligations from this government court order text for BDA/government compliance monitoring. "
            "RULES: Quote the EXACT source excerpt verbatim, state why it is an obligation, propose a responsible department, and NEVER invent a calendar due_date (always leave due_date as null — human legal officers calculate verified dates). "
            "Return valid JSON array ONLY (up to 15 items) where each item has keys: "
            '{"page_number": 1, "paragraph_ref": "Para X", "source_excerpt": "...", "extraction_reason": "...", "obligation_text": "...", "proposed_dept": "...", "due_date": null}\n\n'
            f"Order Text:\n{raw_text[:15000]}"
        )
        parsed = parse_json_safely(gemini_generate_text(prompt, temperature=0.1, json_mode=True, timeout=45))
        if isinstance(parsed, list) and parsed:
            cleaned = []
            for item in parsed[:15]:
                if isinstance(item, dict) and item.get("source_excerpt") and item.get("obligation_text"):
                    cleaned.append({
                        "page_number": int(item.get("page_number") or 1),
                        "paragraph_ref": str(item.get("paragraph_ref") or "Para"),
                        "source_excerpt": str(item["source_excerpt"])[:700],
                        "extraction_reason": str(item.get("extraction_reason") or "Operative direction identified by Gemini AI (verify legally)."),
                        "obligation_text": str(item["obligation_text"])[:320],
                        "proposed_dept": str(item.get("proposed_dept") or "Legal Cell"),
                        "due_date": None,  # Never fabricate legal deadline dates
                    })
            if cleaned:
                return cleaned

    # Local regex fallback
    obligation_keywords = [
        r"\bdirected\s+to\b", r"\bshall\s+(?:consider|complete|comply|file|dispose|verify|remove|pay|submit|survey)\b",
        r"\bhereby\s+ordered\b", r"\bcompliance\s+report\b", r"\bwithin\s+\d+\s+(?:weeks?|days?|months?)\b",
        r"\bstatus\s+report\b", r"\brestrain(?:ed)?\b",
    ]
    dept_map = {
        "land": "Land Acquisition / Revenue Wing", "survey": "Survey & Town Planning Wing",
        "khata": "Revenue / Khata Cell", "layout": "Engineering / Town Planning Dept",
        "demolit": "Enforcement / Engineering Wing", "compensat": "Finance & Land Acquisition Cell",
        "affidavit": "Legal Cell", "report": "Legal Cell & Nodal Officer",
    }
    pages = re.split(r"\[Page\s+(\d+)\]", raw_text)
    items: list[dict[str, Any]] = []
    page_chunks = [(int(pages[i]), pages[i + 1]) for i in range(1, len(pages) - 1, 2)] if len(pages) > 1 else [(1, raw_text)]
    para_idx = 0
    for page_no, chunk in page_chunks:
        paragraphs = [p.strip() for p in re.split(r"\n{2,}|(?<=\.)\s+(?=\d+\.)", chunk) if len(p.strip()) > 25]
        for para in paragraphs:
            para_idx += 1
            matched_triggers = [kw for kw in obligation_keywords if re.search(kw, para, flags=re.IGNORECASE)]
            if not matched_triggers:
                continue
            low = para.lower()
            proposed_dept = next((dept for kw, dept in dept_map.items() if kw in low), "General Administration / Legal Cell")
            time_match = re.search(r"within\s+(\d+\s+(?:days?|weeks?|months?))", para, flags=re.IGNORECASE)
            items.append({
                "page_number": page_no,
                "paragraph_ref": f"Para ~{para_idx}",
                "source_excerpt": para[:700],
                "extraction_reason": (
                    f"Matched directive phrase(s): {', '.join(t.replace(chr(92)+'b', '') for t in matched_triggers[:3])}"
                    + (f" (timeline text: '{time_match.group(1)}' — verify exact deadline date legally!)" if time_match else "")
                ),
                "obligation_text": para[:280].replace("\n", " "),
                "proposed_dept": proposed_dept,
                "due_date": None,
            })
            if len(items) >= 20:
                return items
    return items
