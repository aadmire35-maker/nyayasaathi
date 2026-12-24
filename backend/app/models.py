import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_id)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(512), nullable=False)
    full_name = Column(String(200), nullable=False)
    role = Column(String(50), nullable=False, default="citizen", index=True)
    preferred_lang = Column(String(5), nullable=False, default="en")
    phone = Column(String(40), nullable=True)
    district = Column(String(120), nullable=True)
    mfa_enabled = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    is_demo = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class UserSession(Base):
    __tablename__ = "sessions"

    id = Column(String(36), primary_key=True, default=new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_jti = Column(String(80), unique=True, nullable=False, index=True)
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(String(300), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_email = Column(String(255), nullable=True)
    actor_role = Column(String(50), nullable=True)
    action = Column(String(120), nullable=False, index=True)
    resource_type = Column(String(80), nullable=False, index=True)
    resource_id = Column(String(100), nullable=True, index=True)
    status_code = Column(Integer, nullable=True)
    details_json = Column(JSON, default=dict)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class LandProject(Base):
    __tablename__ = "land_projects"

    id = Column(String(36), primary_key=True, default=new_id)
    owner_user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    property_type = Column(String(60), nullable=False)
    district = Column(String(120), nullable=False)
    taluk = Column(String(120), nullable=True)
    hobli = Column(String(120), nullable=True)
    village = Column(String(160), nullable=True)
    survey_number = Column(String(80), nullable=True)
    surnoc = Column(String(40), nullable=True)
    hissa_number = Column(String(40), nullable=True)
    plot_number = Column(String(80), nullable=True)
    khata_property_id = Column(String(120), nullable=True)
    extent_text = Column(String(120), nullable=True)
    extent_sqft = Column(Float, nullable=True)
    boundaries_json = Column(JSON, default=dict)
    seller_name = Column(String(200), nullable=True)
    claimed_basis = Column(String(200), nullable=True)
    proposed_value_inr = Column(Float, nullable=True)
    doc_period_years = Column(Integer, default=30)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    status = Column(String(40), default="in_review", nullable=False)
    journey_json = Column(JSON, default=list)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    checklist_items = relationship("LandChecklistItem", back_populates="project", cascade="all, delete-orphan")
    ownership_events = relationship("OwnershipEvent", back_populates="project", cascade="all, delete-orphan")
    risk_flags = relationship("LandRiskFlag", back_populates="project", cascade="all, delete-orphan")
    gda_checks = relationship("GDACheck", back_populates="project", cascade="all, delete-orphan")


class LandChecklistItem(Base):
    __tablename__ = "land_checklist_items"

    id = Column(String(36), primary_key=True, default=new_id)
    land_project_id = Column(String(36), ForeignKey("land_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type = Column(String(100), nullable=False)
    label = Column(String(200), nullable=False)
    category = Column(String(80), nullable=False, default="Core Title & Revenue")
    is_recommended = Column(Boolean, default=True, nullable=False)
    reason = Column(Text, nullable=True)
    status = Column(String(40), default="pending", nullable=False)  # pending | uploaded | verified | not_applicable
    linked_document_id = Column(String(36), nullable=True)
    notes = Column(Text, nullable=True)
    project = relationship("LandProject", back_populates="checklist_items")


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=new_id)
    owner_user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    land_project_id = Column(String(36), ForeignKey("land_projects.id", ondelete="SET NULL"), nullable=True, index=True)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="SET NULL"), nullable=True, index=True)
    original_filename = Column(String(255), nullable=False)
    storage_key = Column(String(255), unique=True, nullable=False)
    mime_type = Column(String(120), nullable=False)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    sha256_hash = Column(String(64), nullable=False, index=True)
    page_count = Column(Integer, nullable=False, default=1)
    detected_doc_type = Column(String(120), nullable=False, default="unknown")
    user_doc_type = Column(String(120), nullable=True)
    confidence_score = Column(Float, nullable=False, default=0.0)
    quality_json = Column(JSON, default=dict)
    ocr_engine = Column(String(120), nullable=False, default="metadata_fallback")
    extracted_text = Column(Text, nullable=True)
    extracted_fields = Column(JSON, default=dict)
    page_refs_json = Column(JSON, default=list)
    explanation_en = Column(Text, nullable=True)
    explanation_kn = Column(Text, nullable=True)
    explanation_hi = Column(Text, nullable=True)
    warning_flags_json = Column(JSON, default=list)
    next_checks_json = Column(JSON, default=list)
    verification_status = Column(String(60), nullable=False, default="unverified_upload")
    user_corrected = Column(Boolean, nullable=False, default=False)
    is_demo = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class DocumentConsent(Base):
    __tablename__ = "document_consents"

    id = Column(String(36), primary_key=True, default=new_id)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    granted_by = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    granted_to = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    purpose = Column(String(255), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class DocumentComparison(Base):
    __tablename__ = "document_comparisons"

    id = Column(String(36), primary_key=True, default=new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_a_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    doc_b_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    differences_json = Column(JSON, default=list)
    summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class OwnershipEvent(Base):
    __tablename__ = "ownership_events"

    id = Column(String(36), primary_key=True, default=new_id)
    land_project_id = Column(String(36), ForeignKey("land_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    transferor_name = Column(String(200), nullable=True)
    transferee_name = Column(String(200), nullable=False)
    document_type = Column(String(120), nullable=False)
    registration_no = Column(String(120), nullable=True)
    event_date = Column(String(30), nullable=True)
    survey_number = Column(String(80), nullable=True)
    extent_text = Column(String(120), nullable=True)
    consideration_inr = Column(Float, nullable=True)
    ocr_confidence = Column(Float, nullable=True)
    verification_status = Column(String(60), default="pending_official_check", nullable=False)
    discrepancy_note = Column(Text, nullable=True)
    sort_order = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("LandProject", back_populates="ownership_events")


class LandRiskFlag(Base):
    __tablename__ = "land_risk_flags"

    id = Column(String(36), primary_key=True, default=new_id)
    land_project_id = Column(String(36), ForeignKey("land_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    severity = Column(String(15), nullable=False)  # green | amber | red | grey
    category = Column(String(100), nullable=False)
    status_label = Column(String(120), nullable=False)
    title = Column(String(255), nullable=False)
    explanation = Column(Text, nullable=False)
    source_docs_json = Column(JSON, default=list)
    recommended_action = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("LandProject", back_populates="risk_flags")


class GDACheck(Base):
    __tablename__ = "gda_checks"

    id = Column(String(36), primary_key=True, default=new_id)
    land_project_id = Column(String(36), ForeignKey("land_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    layout_approval_no = Column(String(120), nullable=True)
    layout_name = Column(String(200), nullable=True)
    plot_number = Column(String(80), nullable=True)
    survey_number = Column(String(80), nullable=True)
    dimensions_text = Column(String(120), nullable=True)
    boundaries_text = Column(Text, nullable=True)
    allotment_ref = Column(String(120), nullable=True)
    conversion_ref = Column(String(120), nullable=True)
    khata_ref = Column(String(120), nullable=True)
    comparison_notes = Column(JSON, default=list)
    official_status = Column(String(80), default="manual_official_verification_required", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("LandProject", back_populates="gda_checks")


class GPSObservation(Base):
    __tablename__ = "gps_observations"

    id = Column(String(36), primary_key=True, default=new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    land_project_id = Column(String(36), ForeignKey("land_projects.id", ondelete="SET NULL"), nullable=True)
    input_method = Column(String(40), nullable=False)  # browser_gps | lat_lng | geotagged_image | map_pin
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    accuracy_meters = Column(Float, nullable=True)
    source_label = Column(String(200), nullable=False)
    match_status = Column(String(80), nullable=False)
    matched_parcel_json = Column(JSON, default=dict)
    consent_saved = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Case(Base):
    __tablename__ = "cases"

    id = Column(String(36), primary_key=True, default=new_id)
    owner_user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    category = Column(String(80), nullable=False, index=True)
    incident_date = Column(String(30), nullable=True)
    district = Column(String(120), nullable=True)
    summary = Column(Text, nullable=True)
    status = Column(String(40), default="open", nullable=False)
    is_confidential = Column(Boolean, default=False, nullable=False)
    checklist_json = Column(JSON, default=list)
    safety_note = Column(Text, nullable=True)
    shared_advocate_id = Column(String(36), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    evidence_items = relationship("EvidenceItem", back_populates="case", cascade="all, delete-orphan")
    timeline_events = relationship("CaseTimelineEvent", back_populates="case", cascade="all, delete-orphan")


class EvidenceItem(Base):
    __tablename__ = "evidence_items"

    id = Column(String(36), primary_key=True, default=new_id)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    evidence_type = Column(String(80), nullable=False)
    title = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=True)
    storage_key = Column(String(255), nullable=True)
    mime_type = Column(String(120), nullable=True)
    file_size_bytes = Column(Integer, default=0)
    sha256_hash = Column(String(64), nullable=True)
    source_description = Column(Text, nullable=True)
    event_date = Column(String(30), nullable=True)
    user_notes = Column(Text, nullable=True)
    version_no = Column(Integer, default=1, nullable=False)
    access_history_json = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    case = relationship("Case", back_populates="evidence_items")


class CaseTimelineEvent(Base):
    __tablename__ = "case_timeline_events"

    id = Column(String(36), primary_key=True, default=new_id)
    case_id = Column(String(36), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    event_date = Column(String(30), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    event_type = Column(String(60), default="update", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    case = relationship("Case", back_populates="timeline_events")


class StudentReport(Base):
    __tablename__ = "student_reports"

    id = Column(String(36), primary_key=True, default=new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic = Column(String(80), nullable=False)
    institution_type = Column(String(80), nullable=True)
    incident_summary = Column(Text, nullable=False)
    desired_support = Column(String(120), nullable=True)
    privacy_mode = Column(String(40), default="private_draft", nullable=False)
    status = Column(String(40), default="saved_confidential", nullable=False)
    guidance_json = Column(JSON, default=dict)
    draft_complaint = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AIConversation(Base):
    __tablename__ = "ai_conversations"

    id = Column(String(36), primary_key=True, default=new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    language = Column(String(5), default="en", nullable=False)
    topic_tag = Column(String(80), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    messages = relationship("AIMessage", back_populates="conversation", cascade="all, delete-orphan")


class AIMessage(Base):
    __tablename__ = "ai_messages"

    id = Column(String(36), primary_key=True, default=new_id)
    conversation_id = Column(String(36), ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(20), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    structured_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    conversation = relationship("AIConversation", back_populates="messages")


class LawProvision(Base):
    __tablename__ = "law_provisions"

    id = Column(String(36), primary_key=True, default=new_id)
    act_name = Column(String(255), nullable=False, index=True)
    act_short_code = Column(String(40), nullable=False, index=True)
    section_number = Column(String(60), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    category = Column(String(80), nullable=False, index=True)
    jurisdiction = Column(String(60), default="India", nullable=False)
    statutory_text = Column(Text, nullable=False)
    simple_en = Column(Text, nullable=False)
    simple_kn = Column(Text, nullable=False)
    simple_hi = Column(Text, nullable=False)
    ingredients_json = Column(JSON, default=list)
    exceptions_text = Column(Text, nullable=True)
    cognizable_status = Column(String(80), nullable=True)
    bailable_status = Column(String(80), nullable=True)
    punishment_range = Column(Text, nullable=True)
    procedure_summary = Column(Text, nullable=True)
    amendment_status = Column(String(120), nullable=True)
    source_url = Column(String(500), nullable=True)
    last_verified_date = Column(String(30), nullable=False)
    keywords = Column(Text, nullable=True)


class SavedResearch(Base):
    __tablename__ = "saved_research"

    id = Column(String(36), primary_key=True, default=new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    item_type = Column(String(50), nullable=False)  # law | constitution | ai_answer | simulation
    title = Column(String(255), nullable=False)
    reference_id = Column(String(100), nullable=True)
    summary = Column(Text, nullable=True)
    source_url = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class SimulationSession(Base):
    __tablename__ = "simulation_sessions"

    id = Column(String(36), primary_key=True, default=new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    category = Column(String(80), nullable=False)
    facts_text = Column(Text, nullable=False)
    evidence_notes = Column(Text, nullable=True)
    analysis_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AdvocateProfile(Base):
    __tablename__ = "advocate_profiles"

    id = Column(String(36), primary_key=True, default=new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    display_name = Column(String(200), nullable=False)
    bar_enrollment_ref = Column(String(120), nullable=False)
    verification_status = Column(String(60), default="demo_unverified_placeholder", nullable=False)
    practice_areas_json = Column(JSON, default=list)
    district = Column(String(120), nullable=False)
    court_location = Column(String(200), nullable=False)
    languages_json = Column(JSON, default=list)
    consultation_modes_json = Column(JSON, default=list)
    availability_text = Column(String(200), nullable=True)
    fee_range_inr = Column(String(120), nullable=True)
    bio = Column(Text, nullable=True)
    is_demo = Column(Boolean, default=True, nullable=False)


class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(String(36), primary_key=True, default=new_id)
    client_user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    advocate_profile_id = Column(String(36), ForeignKey("advocate_profiles.id", ondelete="CASCADE"), nullable=False)
    scheduled_for = Column(String(40), nullable=False)
    mode = Column(String(40), default="video", nullable=False)
    topic = Column(String(255), nullable=False)
    notes = Column(Text, nullable=True)
    consent_acknowledged = Column(Boolean, default=False, nullable=False)
    shared_document_ids_json = Column(JSON, default=list)
    status = Column(String(40), default="requested", nullable=False)
    advocate_response = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class GovtCourtOrder(Base):
    __tablename__ = "govt_court_orders"

    id = Column(String(36), primary_key=True, default=new_id)
    uploaded_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    authority_name = Column(String(200), nullable=False)
    court_name = Column(String(200), nullable=False)
    case_number = Column(String(120), nullable=False)
    order_date = Column(String(30), nullable=True)
    summary = Column(Text, nullable=True)
    original_filename = Column(String(255), nullable=True)
    storage_key = Column(String(255), nullable=True)
    sha256_hash = Column(String(64), nullable=True)
    raw_text = Column(Text, nullable=True)
    status = Column(String(60), default="pending_legal_verification", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    obligations = relationship("GovtOrderObligation", back_populates="order", cascade="all, delete-orphan")


class GovtOrderObligation(Base):
    __tablename__ = "govt_order_obligations"

    id = Column(String(36), primary_key=True, default=new_id)
    order_id = Column(String(36), ForeignKey("govt_court_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    page_number = Column(Integer, default=1)
    paragraph_ref = Column(String(60), nullable=True)
    source_excerpt = Column(Text, nullable=False)
    extraction_reason = Column(Text, nullable=False)
    obligation_text = Column(Text, nullable=False)
    proposed_dept = Column(String(150), nullable=True)
    assigned_officer = Column(String(150), nullable=True)
    due_date = Column(String(30), nullable=True)
    legal_verified_by = Column(String(36), nullable=True)
    legal_verified_at = Column(DateTime(timezone=True), nullable=True)
    compliance_status = Column(String(60), default="pending_verification", nullable=False)
    risk_level = Column(String(20), default="amber", nullable=False)
    escalation_level = Column(String(60), default="standard", nullable=False)
    evidence_notes_json = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    order = relationship("GovtCourtOrder", back_populates="obligations")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(60), default="reminder", nullable=False)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    due_date = Column(String(30), nullable=True)
    channel = Column(String(30), default="in_app", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    is_verified_deadline = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class LegalUpdate(Base):
    __tablename__ = "legal_updates"

    id = Column(String(36), primary_key=True, default=new_id)
    act_or_topic = Column(String(200), nullable=False)
    summary = Column(Text, nullable=False)
    effective_date = Column(String(30), nullable=True)
    source_url = Column(String(500), nullable=True)
    status = Column(String(40), default="reviewed", nullable=False)
    recorded_by = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
