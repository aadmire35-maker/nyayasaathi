-- NyayaSaathi PostgreSQL + PostGIS Production Reference Schema
-- Note: Local development uses SQLite via SQLAlchemy ORM (same entity model)
-- for zero-setup execution. For production deployment, enable PostGIS and run
-- this DDL (or Alembic migrations derived from backend/app/models.py).

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email           TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    full_name       TEXT NOT NULL,
    role            TEXT NOT NULL CHECK (role IN (
        'citizen', 'land_buyer', 'land_seller', 'student',
        'advocate', 'legal_researcher', 'admin',
        'govt_dept_officer', 'govt_legal_officer', 'auditor'
    )),
    preferred_lang  TEXT NOT NULL DEFAULT 'en' CHECK (preferred_lang IN ('en', 'kn', 'hi')),
    phone           TEXT,
    district        TEXT,
    mfa_enabled     BOOLEAN NOT NULL DEFAULT FALSE,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE sessions (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_jti       TEXT NOT NULL UNIQUE,
    ip_address      TEXT,
    user_agent      TEXT,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE audit_logs (
    id              BIGSERIAL PRIMARY KEY,
    user_id         UUID REFERENCES users(id) ON DELETE SET NULL,
    actor_role      TEXT,
    action          TEXT NOT NULL,
    resource_type   TEXT NOT NULL,
    resource_id     TEXT,
    status_code     INTEGER,
    details_json    JSONB DEFAULT '{}'::jsonb,
    ip_address      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_audit_logs_user_created ON audit_logs (user_id, created_at DESC);
CREATE INDEX idx_audit_logs_resource ON audit_logs (resource_type, resource_id);

CREATE TABLE land_projects (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    owner_user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title               TEXT NOT NULL,
    property_type       TEXT NOT NULL,
    district            TEXT NOT NULL,
    taluk               TEXT,
    hobli               TEXT,
    village             TEXT,
    survey_number       TEXT,
    surnoc              TEXT,
    hissa_number        TEXT,
    plot_number         TEXT,
    khata_property_id   TEXT,
    extent_text         TEXT,
    extent_sqft         DOUBLE PRECISION,
    boundaries_json     JSONB DEFAULT '{}'::jsonb,
    seller_name         TEXT,
    claimed_basis       TEXT,
    proposed_value_inr  NUMERIC(15, 2),
    doc_period_years    INTEGER DEFAULT 30,
    centroid_geom       GEOMETRY(Point, 4326),
    status              TEXT NOT NULL DEFAULT 'in_review',
    journey_json        JSONB DEFAULT '[]'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_land_projects_centroid ON land_projects USING GIST (centroid_geom);

CREATE TABLE documents (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    owner_user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    land_project_id     UUID REFERENCES land_projects(id) ON DELETE SET NULL,
    case_id             UUID,
    original_filename   TEXT NOT NULL,
    storage_key         TEXT NOT NULL UNIQUE,
    mime_type           TEXT NOT NULL,
    file_size_bytes     BIGINT NOT NULL,
    sha256_hash         TEXT NOT NULL,
    page_count          INTEGER NOT NULL DEFAULT 1,
    detected_doc_type   TEXT NOT NULL,
    user_doc_type       TEXT,
    confidence_score    DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    quality_json        JSONB DEFAULT '{}'::jsonb,
    ocr_engine          TEXT NOT NULL,
    extracted_text      TEXT,
    extracted_fields    JSONB DEFAULT '{}'::jsonb,
    explanation_en      TEXT,
    explanation_kn      TEXT,
    explanation_hi      TEXT,
    warning_flags_json  JSONB DEFAULT '[]'::jsonb,
    verification_status TEXT NOT NULL DEFAULT 'unverified_upload',
    is_demo             BOOLEAN NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE document_consents (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id     UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    granted_by      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    granted_to      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose         TEXT NOT NULL,
    expires_at      TIMESTAMPTZ,
    revoked_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE ownership_events (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    land_project_id     UUID NOT NULL REFERENCES land_projects(id) ON DELETE CASCADE,
    document_id         UUID REFERENCES documents(id) ON DELETE SET NULL,
    transferor_name     TEXT,
    transferee_name     TEXT NOT NULL,
    document_type       TEXT NOT NULL,
    registration_no     TEXT,
    event_date          DATE,
    survey_number       TEXT,
    extent_text         TEXT,
    consideration_inr   NUMERIC(15, 2),
    ocr_confidence      DOUBLE PRECISION,
    verification_status TEXT NOT NULL DEFAULT 'pending_official_check',
    discrepancy_note    TEXT,
    sort_order          INTEGER NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE land_risk_flags (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    land_project_id     UUID NOT NULL REFERENCES land_projects(id) ON DELETE CASCADE,
    severity            TEXT NOT NULL CHECK (severity IN ('green', 'amber', 'red', 'grey')),
    category            TEXT NOT NULL,
    status_label        TEXT NOT NULL,
    title               TEXT NOT NULL,
    explanation         TEXT NOT NULL,
    source_docs_json    JSONB DEFAULT '[]'::jsonb,
    recommended_action  TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE gps_observations (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id             UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    land_project_id     UUID REFERENCES land_projects(id) ON DELETE SET NULL,
    input_method        TEXT NOT NULL,
    latitude            DOUBLE PRECISION NOT NULL,
    longitude           DOUBLE PRECISION NOT NULL,
    geom                GEOMETRY(Point, 4326),
    accuracy_meters     DOUBLE PRECISION,
    source_label        TEXT NOT NULL,
    match_status        TEXT NOT NULL,
    matched_parcel_json JSONB DEFAULT '{}'::jsonb,
    consent_saved       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_gps_obs_geom ON gps_observations USING GIST (geom);

CREATE TABLE law_provisions (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    act_name            TEXT NOT NULL,
    act_short_code      TEXT NOT NULL,
    section_number      TEXT NOT NULL,
    title               TEXT NOT NULL,
    category            TEXT NOT NULL,
    jurisdiction        TEXT NOT NULL DEFAULT 'India',
    statutory_text      TEXT NOT NULL,
    simple_en           TEXT NOT NULL,
    simple_kn           TEXT NOT NULL,
    simple_hi           TEXT NOT NULL,
    ingredients_json    JSONB DEFAULT '[]'::jsonb,
    exceptions_text     TEXT,
    cognizable_status   TEXT,
    bailable_status     TEXT,
    punishment_range    TEXT,
    procedure_summary   TEXT,
    amendment_status    TEXT,
    source_url          TEXT,
    last_verified_date  DATE NOT NULL,
    keywords            TEXT
);

CREATE TABLE cases (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    owner_user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title               TEXT NOT NULL,
    category            TEXT NOT NULL,
    incident_date       DATE,
    district            TEXT,
    summary             TEXT,
    status              TEXT NOT NULL DEFAULT 'open',
    is_confidential     BOOLEAN NOT NULL DEFAULT FALSE,
    checklist_json      JSONB DEFAULT '[]'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE evidence_items (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    case_id             UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    owner_user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    evidence_type       TEXT NOT NULL,
    original_filename   TEXT,
    storage_key         TEXT,
    sha256_hash         TEXT,
    source_description  TEXT,
    event_date          DATE,
    user_notes          TEXT,
    version_no          INTEGER NOT NULL DEFAULT 1,
    access_history_json JSONB DEFAULT '[]'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE govt_court_orders (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    uploaded_by         UUID NOT NULL REFERENCES users(id),
    authority_name      TEXT NOT NULL,
    court_name          TEXT NOT NULL,
    case_number         TEXT NOT NULL,
    order_date          DATE,
    document_id         UUID REFERENCES documents(id),
    status              TEXT NOT NULL DEFAULT 'pending_legal_verification',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE govt_order_obligations (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    order_id            UUID NOT NULL REFERENCES govt_court_orders(id) ON DELETE CASCADE,
    page_number         INTEGER,
    paragraph_ref       TEXT,
    source_excerpt      TEXT NOT NULL,
    extraction_reason   TEXT NOT NULL,
    obligation_text     TEXT NOT NULL,
    proposed_dept       TEXT,
    assigned_officer_id UUID REFERENCES users(id),
    due_date            DATE,
    legal_verified_by   UUID REFERENCES users(id),
    legal_verified_at   TIMESTAMPTZ,
    compliance_status   TEXT NOT NULL DEFAULT 'pending_verification',
    risk_level          TEXT NOT NULL DEFAULT 'amber',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
