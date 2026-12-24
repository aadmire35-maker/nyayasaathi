# NyayaSaathi — Testing Matrix & Deployment Roadmap

## 1. Document, Land & GPS Test Scenarios
- Clear / blurry / rotated image uploads → OpenCV sharpness (`blur_score`) & resolution checks flag soft/blurry scans for human review.
- Multi-page PDFs → `pypdf` extracts page-numbered text (`[Page N]`) and warns when a PDF is scanned/image-only without text layer.
- Kannada, Hindi & English documents → Multilingual regex patterns + EN/KN/HI explanations preserved alongside original text.
- Mismatched seller names / different survey numbers / differing extents / overlapping sales → Verified by `run_multiple_sale_and_risk_analysis()` and demonstrated on `[DEMO] GDA Layout Plot #42`.
- POA / court order / acquisition / mortgage release docs → Flagged Amber/Red with "review required", never accused of fraud.
- GPS unavailable / near boundary / geotagged photo without EXIF → Safe error handling, EXIF DMS parser, and strict "no guessed survey/owner" response.

## 2. Deployment Architecture (Production)
1. Provision **PostgreSQL 16 + PostGIS** and apply [database_schema.sql](database_schema.sql).
2. Configure environment variables from `.env.example` (strong 64-char `NYAYASAATHI_SECRET_KEY`, TLS proxy, object storage bucket).
3. Install **Tesseract OCR** with `eng`, `kan`, and `hin` traineddata packs (or configure an approved cloud OCR endpoint).
4. Run FastAPI behind Gunicorn/Uvicorn workers + Nginx TLS reverse proxy; add background queue (Celery/RQ) for large multi-page PDFs.
5. Build frontend (`npm run build`) and serve `frontend/dist/` via CDN/Nginx with `/api` proxied to FastAPI.

## 3. Future Official Integration Roadmap
1. Execute written MoUs for **Bhoomi**, **Kaveri 2.0**, and **Dishaank / KSRSAC** API access.
2. Add **TOTP MFA** enforcement and SSO/Parichay integration for government compliance officers.
3. Add **Bar Council enrollment verification workflow** before activating real advocate profiles.
4. Connect an **approved legal-grounded LLM** behind the existing RAG retrieval layer while keeping authoritative citations mandatory.
5. Add automated **Karnataka Gazette / India Code** editorial review alerts for the Legal Researcher role.
