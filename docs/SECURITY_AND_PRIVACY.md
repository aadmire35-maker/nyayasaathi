# NyayaSaathi — Security, Privacy & Access Control

## 1. Authentication & Session Security
- Passwords hashed with `PBKDF2-HMAC-SHA256` (260,000 iterations, unique random salt per user).
- Session-backed JWTs (`HS256`, `jti` validated against `sessions` table) supporting instant logout revocation.
- MFA flag enforced in data model for privileged roles (`admin`, `govt_legal_officer`, `govt_dept_officer`, `auditor`) — enable hardware/TOTP MFA before production rollout.

## 2. Strict Role-Based Access Control (10 Roles)
- **Citizen/Buyer/Seller/Student:** Own records only. Blocked (`403 Forbidden`) from `/govt-compliance/*` and `/admin/*`.
- **Govt Officers:** Restricted to Government Compliance workspace. **Cannot** automatically view private citizen cases or land documents (`403 Forbidden`).
- **Registered Advocates:** Access private citizen documents/cases **only** when granted an explicit `document_consents` row or `shared_advocate_id`.
- **Self-Registration Guard:** Privileged roles cannot be chosen during `/auth/register`; only an Admin can grant privileged roles.

## 3. File Integrity & Safe Uploads
- Strict extension allowlists and max upload size enforcement (`MAX_UPLOAD_MB=25`).
- Original files saved unmodified under UUID keys in `storage/originals/`; `SHA-256` hash recorded immediately on ingest (supporting BSA 2023 Sec 63 evidentiary readiness).
- User corrections and OCR text are stored separately in database columns so originals are never altered silently.
- Production hardening checklist: add ClamAV malware scanning, S3/GCS server-side encryption at rest, HTTPS/TLS termination, and Redis-backed rate limiting.

## 4. Audit Logging & Data Rights
- Sensitive reads, denials (`403`), uploads, corrections, shares, role changes, legal verifications, and exports write immutable entries to `audit_logs`.
- Users can export their personal archive (`POST /api/v1/auth/export-my-data`) or deactivate non-demo accounts (`DELETE /api/v1/auth/my-account`).

## 5. Student & Vulnerable User Privacy
- Student drafts are stored in private mode (`private_draft`) and are never auto-disclosed to institutions.
- High-risk incident categories surface safety-first and medical-care-first notices (`112`).
