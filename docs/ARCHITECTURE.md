# NyayaSaathi — System Architecture & Implementation Plan

> **Scope:** Karnataka, India | **Languages:** English, Kannada (ಕನ್ನಡ), Hindi (हिन्दी)  
> **Honesty Policy:** External official integrations (Bhoomi, Dishaank/KSRSAC, Kaveri, eCourts, India Code, GDA, LIMBS, High Court of Karnataka) use clearly labeled integration adapters and manual official-document upload workflows unless written authorization and live API credentials are provided.

---

## 1. System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    React 18 + Vite + TypeScript SPA                     │
│  Tailwind CSS · Lucide Icons · Leaflet Maps · Recharts · i18n (EN/KN/HI)│
│  Role-aware Sidebar · Global Search · Notifications · Consent Modals    │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ HTTPS / REST JSON + Multipart Uploads
                                    │ Bearer JWT (Session-validated, RBAC)
┌───────────────────────────────────▼─────────────────────────────────────┐
│                     Python FastAPI Backend (REST API)                   │
│  ┌─────────────┐ ┌──────────────┐ ┌───────────────┐ ┌────────────────┐ │
│  │ Auth & RBAC │ │ Audit Logger │ │ File Security │ │ Integration    │ │
│  │ (10 Roles)  │ │ Middleware   │ │ SHA-256 Hash  │ │ Adapters Layer │ │
│  └─────────────┘ └──────────────┘ └───────────────┘ └────────────────┘ │
│  ┌─────────────┐ ┌──────────────┐ ┌───────────────┐ ┌────────────────┐ │
│  │ OCR / Doc   │ │ Land Due     │ │ Digital Adv.  │ │ Govt Order     │ │
│  │ Classifier  │ │ Diligence &  │ │ Legal RAG     │ │ Compliance     │ │
│  │ & EXIF/PDF  │ │ Risk Engine  │ │ (Verified KB) │ │ Workspace      │ │
│  └─────────────┘ └──────────────┘ └───────────────┘ └────────────────┘ │
└──────────────┬───────────────────────────────────────┬──────────────────┘
               │ SQLAlchemy ORM                        │ Immutable Storage
┌──────────────▼────────────────────┐   ┌──────────────▼──────────────────┐
│  SQLite (local dev zero-setup)    │   │  Encrypted/Scoped File Vault    │
│  PostgreSQL + PostGIS DDL ready   │   │  backend/storage/originals/     │
│  (docs/database_schema.sql)       │   │  backend/storage/derived/       │
└───────────────────────────────────┘   └─────────────────────────────────┘
```

### Key Architectural Guarantees
1. **Strict Server-Side RBAC (10 Roles):**
   - `citizen`, `land_buyer`, `land_seller`, `student`, `advocate`, `legal_researcher`, `admin`, `govt_dept_officer`, `govt_legal_officer`, `auditor`.
   - Citizens **cannot** read `/api/govt-compliance/*` (HTTP 403).
   - Government officers **cannot** read private citizen cases/documents without explicit consent (HTTP 403).
   - Advocates **only** see cases/documents explicitly shared with them via a `document_consents` or `appointments` record (HTTP 403 otherwise).
   - Every access to sensitive resources, uploads, deletions, status changes, and role changes writes an immutable row to `audit_logs`.
2. **Immutable Original Files & Integrity:**
   - Every uploaded document/evidence file computes a `SHA-256` hash on ingest and is stored untouched in `storage/originals/<uuid>`.
   - Annotations, OCR text, and user corrections are stored separately in the database so originals are never silently modified.
3. **Explainable, Non-Overclaiming Intelligence:**
   - OCR quality analyzer uses OpenCV/Pillow (resolution, blur variance via Laplacian, orientation hints, page count via `pypdf`, EXIF GPS extraction via Pillow).
   - Document classifier & field extractor use multilingual pattern engines (English, Kannada, Hindi) + user-editable corrections. Clearly marks when a native Tesseract/cloud OCR binary is unavailable (`OCR_ENGINE_FALLBACK_METADATA_MODE` vs `TESSERACT_AVAILABLE`).
   - Land Due Diligence Engine cross-verifies survey number, surnoc/hissa, plot number, extent, boundaries, seller name, dates, and registration numbers across uploaded documents — reporting exact source document IDs, page references, and field diffs without claiming guaranteed clear title or accusing anyone of fraud.
   - Digital Advocate uses Retrieval-Augmented Generation grounded strictly against the versioned `law_provisions` table (BNS 2023, BNSS 2023, BSA 2023, Constitution of India, Karnataka Land Revenue Act, Registration Act, Karnataka Town & Country Planning Act, Transfer of Property Act, Anti-Ragging UGC Regulations, etc.).

---

## 2. Database Entities

All tables are defined in SQLAlchemy (`backend/app/models.py`) and mirrored in PostgreSQL + PostGIS DDL (`docs/database_schema.sql`):

- **Identity & Access:** `users`, `sessions`, `audit_logs`, `document_consents`
- **Documents & OCR:** `documents`, `document_pages`, `document_comparisons`, `sample_document_types`
- **Land Due Diligence:** `land_projects`, `land_checklist_items`, `ownership_events`, `land_risk_flags`, `gps_observations`, `gda_checks`
- **Digital Advocate & Laws:** `ai_conversations`, `ai_messages`, `law_provisions`, `law_comparisons`, `constitution_topics`, `saved_research`
- **Cases, Evidence & Students:** `cases`, `evidence_items`, `case_timeline_events`, `student_reports`
- **Human Advocates:** `advocate_profiles`, `appointments`
- **Courtroom Simulation:** `simulation_sessions`
- **Government Compliance (Restricted):** `govt_court_orders`, `govt_order_obligations`, `govt_compliance_evidence`
- **Operations:** `notifications`, `integration_sources`, `legal_updates`

---

## 3. Complete Screen List (20 Modules / Views)

1. `/login` & `/register` — Auth, role selection (citizen/buyer/seller/student/advocate; privileged roles require admin provisioning), MFA notice for privileged roles.
2. `/` — Home Overview (real database counts, quick legal assistance grid, active reminders, recent activity).
3. `/advocate-ai` — AI Digital Advocate (typed + Web Speech API voice input, TTS, EN/KN/HI explanations, authoritative wording toggle, follow-up questions, draft complaint generator, handoff to advocate).
4. `/documents` — Upload & Identify Document (drag/drop + camera capture, quality check, OCR text & fields, editable corrections, side-by-side comparison, 27-type Illustrative Sample Document Gallery).
5. `/land` — Land Purchase Verification (multi-panel workspace: property profile + adaptive checklist | document preview, OCR & ownership timeline | risk flags, discrepancies & actions | GPS map, survey & advocate review; GDA layout tab; downloadable HTML/JSON due-diligence report; complete buyer journey tracker).
6. `/land/risk-checker` — Dedicated Multiple-Sale & Ownership Conflict Checker.
7. `/land/gps` — GPS-Based Land Identification (Leaflet interactive Karnataka map, 4 input methods: browser GPS, lat/lng, geotagged image EXIF, manual map pin/survey lookup; Dishaank comparison guidance).
8. `/land/gda` — GDA (Gulbarga Development Authority) Layout Verification.
9. `/cases` — Case & Evidence Manager (16 incident categories, tailored checklists, immutable SHA-256 evidence vault, access log, exportable evidence index, timeline).
10. `/student` — Student Legal Help (trauma-informed UI, ragging/harassment/cyberbullying/hostel/discrimination topics, confidential report draft, escalation guide, emergency resources placeholder clearly flagged to verify before production).
11. `/laws` — Laws, Sections, Rights & Punishments (searchable BNS 2023, BNSS 2023, BSA 2023, Constitution, Karnataka Acts; side-by-side comparisons like Theft vs Robbery, Hurt vs Grievous Hurt, Murder vs Culpable Homicide).
12. `/constitution` — Constitution, Citizen Rights & Public Order (interactive rights cards, peaceful protest & lawful restrictions guide, complaint routes).
13. `/simulation` — Educational Courtroom Simulation Room (6-role structured analysis: Citizen/Applicant, Side A, Side B, Research Assistant, Evidence Reviewer, Judicial Learning Assistant).
14. `/advocates` — Verified Human Advocate Directory (clearly labeled demo profiles — NOT bar-verified) & appointment booking with consent-based document sharing.
15. `/appointments` — My Appointments, Reminders & Consultation History.
16. `/notifications` — Notifications, Reminders, Case Timelines & Saved Legal Research.
17. `/govt-compliance` — **Restricted** BDA / Government Court-Order Compliance Monitoring (accessible only to `govt_dept_officer`, `govt_legal_officer`, `admin`, `auditor`).
18. `/integrations` — Real-Time Legal & Land Data Integration Hub (Bhoomi, Dishaank, Kaveri, eCourts, India Code, HC of Karnataka, GDA, LIMBS — transparent adapter statuses & guided official links).
19. `/admin` — **Restricted** Admin & Legal Knowledge Management, User Roles, Legal Update Log & System Audit Logs.
20. `/profile` — User Profile, Language (EN/KN/HI), Privacy/Consent Controls, Data Export & Deletion Requests.

---

## 4. Core User Journeys

1. **Land Buyer Due Diligence:** Register as `land_buyer` → Create property project (Agricultural / Converted / Residential / GDA Plot / Apartment) → Upload RTC, EC, Sale Deeds, Survey Sketch, Mutation → Inspect OCR & correct fields → Build/review chronological Ownership Timeline → Run Multiple-Sale & Conflict Checker → Pin/verify parcel on GPS Map (compare against Dishaank) → Download Decision Report (Green/Amber/Red/Grey status model) → Share package with an advocate via consent.
2. **Citizen Incident & Evidence Prep:** Describe incident to AI Digital Advocate (voice or text in KN/HI/EN) → Review potentially relevant BNS/BNSS provisions with authoritative text & disclaimer → Generate draft complaint summary → Start Case in Case Manager → Upload evidence with automatic SHA-256 hash → Track timeline & book advocate appointment.
3. **Student Confidential Help:** Open Student Rights portal → Select incident topic (e.g., Ragging) → Review trauma-informed checklist & anti-ragging escalation route → Save private confidential draft (never auto-disclosed to institutions).
4. **Government Legal Officer Order Compliance:** Sign in as `govt_legal_officer` → Upload court order PDF → Extract operative directions with page/paragraph citations → Human legal verification → Assign direction to `govt_dept_officer` with deadline → Upload compliance evidence → Legal-cell verify → Export compliance report & inspect immutable audit log.
5. **Cross-Role Access Denial Check:** Citizen requests `/api/govt-compliance/orders` → 403 Forbidden (logged in `audit_logs`). Government officer requests citizen case → 403 Forbidden. Advocate requests unshared document → 403 Forbidden.

---

## 5. REST API Plan (Prefix: `/api/v1`)

| Domain | Endpoints |
|---|---|
| **Auth & Users** | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `PATCH /auth/me`, `POST /auth/export-my-data`, `DELETE /auth/my-account`, `GET /users/roles` |
| **Dashboard** | `GET /dashboard/summary`, `GET /search?q=...` |
| **Digital Advocate** | `GET /advocate-ai/conversations`, `POST /advocate-ai/ask`, `GET /advocate-ai/conversations/{id}`, `POST /advocate-ai/conversations/{id}/draft`, `DELETE /advocate-ai/conversations/{id}` |
| **Documents & Library** | `GET /documents`, `POST /documents/upload`, `GET /documents/{id}`, `PATCH /documents/{id}`, `GET /documents/{id}/file`, `DELETE /documents/{id}`, `POST /documents/compare`, `GET /documents/library/samples`, `POST /documents/{id}/share` |
| **Land Verification** | `GET /land/projects`, `POST /land/projects`, `GET /land/projects/{id}`, `PATCH /land/projects/{id}`, `POST /land/projects/{id}/checklist`, `PATCH /land/checklist/{item_id}`, `POST /land/projects/{id}/ownership-events`, `DELETE /land/ownership-events/{event_id}`, `POST /land/projects/{id}/analyze-risks`, `GET /land/projects/{id}/report`, `POST /land/projects/{id}/gda-check`, `POST /land/projects/{id}/journey-step` |
| **GPS Finder** | `POST /gps/identify`, `POST /gps/extract-exif`, `GET /gps/observations` |
| **Cases & Evidence** | `GET /cases`, `POST /cases`, `GET /cases/{id}`, `PATCH /cases/{id}`, `GET /cases/templates/{category}`, `POST /cases/{id}/evidence`, `GET /cases/{id}/evidence/{ev_id}/file`, `GET /cases/{id}/evidence-index`, `POST /cases/{id}/timeline` |
| **Student Rights** | `GET /student/topics`, `GET /student/reports`, `POST /student/reports`, `PATCH /student/reports/{id}`, `DELETE /student/reports/{id}` |
| **Laws & Constitution** | `GET /laws`, `GET /laws/{id}`, `GET /laws/comparisons`, `GET /constitution/topics`, `GET /research/saved`, `POST /research/saved`, `DELETE /research/saved/{id}` |
| **Simulation** | `GET /simulation/sessions`, `POST /simulation/run`, `GET /simulation/sessions/{id}` |
| **Human Advocates** | `GET /advocates`, `GET /advocates/{id}`, `GET /appointments`, `POST /appointments`, `PATCH /appointments/{id}` |
| **Govt Compliance** | `GET /govt-compliance/orders`, `POST /govt-compliance/orders`, `GET /govt-compliance/orders/{id}`, `POST /govt-compliance/obligations/{id}/verify`, `PATCH /govt-compliance/obligations/{id}`, `POST /govt-compliance/obligations/{id}/evidence`, `GET /govt-compliance/dashboard`, `GET /govt-compliance/export` |
| **Notifications & Integrations** | `GET /notifications`, `POST /notifications`, `PATCH /notifications/{id}/read`, `GET /integrations`, `POST /integrations/{code}/probe` |
| **Admin & Audit** | `GET /admin/audit-logs`, `GET /admin/users`, `PATCH /admin/users/{id}/role`, `POST /admin/laws`, `GET /admin/legal-updates`, `POST /admin/legal-updates` |
