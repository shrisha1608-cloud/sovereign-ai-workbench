import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, ForeignKey, Text, JSON, false
from sqlalchemy.orm import relationship
from app.database.session import Base

def utcnow() -> datetime:
    """UTC without a timezone mark, which is what every DateTime column here stores.
    A marked value would be shifted by PostgreSQL to the time zone of its session."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

def generate_uuid():
    return str(uuid.uuid4())

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), default="ENGINEER")  # ADMIN, ENGINEER, OPERATOR, VIEWER
    department = Column(String(100), default="Operations")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    documents = relationship("Document", back_populates="owner")
    conversations = relationship("Conversation", back_populates="user")
    audit_logs = relationship("AuditLog", back_populates="user")

class Document(Base):
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    filename = Column(String(255), nullable=False)
    filepath = Column(String(500), nullable=False)
    mime_type = Column(String(100), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    department = Column(String(100), default="General")
    security_classification = Column(String(50), default="INTERNAL")  # PUBLIC, INTERNAL, RESTRICTED, CONFIDENTIAL
    owner_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    status = Column(String(50), default="QUEUED")  # QUEUED, PROCESSING, INDEXED, FAILED
    error = Column(Text, nullable=True)  # why it failed, in words for the user
    attempts = Column(Integer, nullable=False, default=0, server_default="0")
    chunk_count = Column(Integer, default=0)
    uploaded_at = Column(DateTime, default=utcnow)

    owner = relationship("User", back_populates="documents")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")

class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    document_id = Column(String(36), ForeignKey("documents.id"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    page_number = Column(Integer, default=1)
    section_title = Column(String(255), nullable=True)
    content = Column(Text, nullable=False)
    metadata_json = Column(JSON, nullable=True)

    document = relationship("Document", back_populates="chunks")

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(255), nullable=False, default="Industrial Analysis Session")
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="conversation", cascade="all, delete-orphan")

class Message(Base):
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), nullable=False)
    sender = Column(String(50), nullable=False)  # user, assistant, system
    agent_name = Column(String(100), nullable=True)
    content = Column(Text, nullable=False)
    metadata_json = Column(JSON, nullable=True)  # citations, confidence, risk_level, tool_steps
    created_at = Column(DateTime, default=utcnow)

    conversation = relationship("Conversation", back_populates="messages")

class AgentRun(Base):
    __tablename__ = "agent_runs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), nullable=False)
    agent_name = Column(String(100), nullable=False)
    status = Column(String(50), default="COMPLETED")  # RUNNING, COMPLETED, FAILED
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    execution_time_ms = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow)

    conversation = relationship("Conversation", back_populates="agent_runs")
    tool_calls = relationship("ToolCall", back_populates="agent_run", cascade="all, delete-orphan")

class ToolCall(Base):
    __tablename__ = "tool_calls"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    agent_run_id = Column(String(36), ForeignKey("agent_runs.id"), nullable=False)
    tool_name = Column(String(100), nullable=False)
    parameters_json = Column(JSON, nullable=True)
    result_json = Column(JSON, nullable=True)
    status = Column(String(50), default="SUCCESS")
    executed_at = Column(DateTime, default=utcnow)

    agent_run = relationship("AgentRun", back_populates="tool_calls")

class Machine(Base):
    __tablename__ = "machines"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    machine_code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False)  # Gas Turbine, Feed Pump, Compressor, CNC Lathe
    department = Column(String(100), default="")
    location = Column(String(255), default="")
    installed_at = Column(DateTime, default=utcnow)

    maintenance_records = relationship("MaintenanceRecord", back_populates="machine", cascade="all, delete-orphan")
    inspection_records = relationship("InspectionRecord", back_populates="machine", cascade="all, delete-orphan")
    investigations = relationship("Investigation", back_populates="machine", cascade="all, delete-orphan")

class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    machine_id = Column(String(36), ForeignKey("machines.id"), nullable=False)
    date = Column(String(50), nullable=False)
    technician = Column(String(255), nullable=False)
    issue = Column(Text, nullable=False)
    action_taken = Column(Text, nullable=False)
    status = Column(String(50), default="CLOSED")

    machine = relationship("Machine", back_populates="maintenance_records")

class InspectionRecord(Base):
    __tablename__ = "inspection_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    machine_id = Column(String(36), ForeignKey("machines.id"), nullable=False)
    image_path = Column(String(500), nullable=False)
    observation = Column(Text, nullable=False)
    defect_severity = Column(String(50))  # NORMAL, WARNING, CRITICAL
    image_quality = Column(String(20), nullable=True)
    findings_json = Column(JSON, nullable=True)
    model_name = Column(String(100), nullable=True)
    created_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    recommended_action = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=utcnow)

    machine = relationship("Machine", back_populates="inspection_records")

class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    machine_id = Column(String(36), ForeignKey("machines.id"), nullable=False)
    title = Column(String(255), nullable=False)
    status = Column(String(50), default="COMPLETED")  # IN_PROGRESS, COMPLETED
    issue = Column(Text, nullable=True)
    probable_root_cause = Column(Text, nullable=False)  # the model's summary
    hypotheses_json = Column(JSON, nullable=True)
    evidence_json = Column(JSON, nullable=True)
    missing_json = Column(JSON, nullable=True)
    recommendation = Column(Text, nullable=False)
    model_name = Column(String(100), nullable=True)
    created_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow)

    machine = relationship("Machine", back_populates="investigations")

class SensorDataset(Base):
    __tablename__ = "sensor_datasets"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    machine_id = Column(String(36), ForeignKey("machines.id"), nullable=True)
    file_path = Column(String(500), nullable=False)
    record_count = Column(Integer, default=0)
    metrics_summary_json = Column(JSON, nullable=True)
    uploaded_at = Column(DateTime, default=utcnow)
    checked = Column(Boolean, nullable=False, default=False, server_default=false())  # compared with a baseline

    anomalies = relationship("Anomaly", back_populates="dataset", cascade="all, delete-orphan")

class AuditLog(Base):
    """Written with db.add(AuditLog(...)). app/services/audit_chain.py numbers and signs each entry."""
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    timestamp = Column(DateTime, default=utcnow, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    action = Column(String(100), nullable=False)
    resource = Column(String(255), nullable=False)
    details = Column(Text, nullable=True)
    status = Column(String(50), default="SUCCESS")
    seq = Column(Integer, nullable=True, unique=True)  # empty for entries from before Phase 5
    hash = Column(String(64), nullable=True)

    user = relationship("User", back_populates="audit_logs")

class AuditHead(Base):
    """One row: the number and fingerprint of the newest audit entry."""
    __tablename__ = "audit_head"

    id = Column(Integer, primary_key=True)
    seq = Column(Integer, nullable=False)
    hash = Column(String(64), nullable=False)

class AppSetting(Base):
    """Choices an administrator makes in the interface. They override .env."""
    __tablename__ = "app_settings"

    key = Column(String(100), primary_key=True)
    value = Column(String(500), nullable=False)

class Recommendation(Base):
    """A proposal. It has no effect until a manager approves it."""
    __tablename__ = "recommendations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    machine_id = Column(String(36), ForeignKey("machines.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    priority = Column(String(20), nullable=False)  # LOW, NORMAL, HIGH, URGENT
    source = Column(String(20), nullable=False)  # MANUAL, CHAT, INSPECTION, INVESTIGATION, ANOMALY
    status = Column(String(20), nullable=False, default="PENDING")  # PENDING, APPROVED, REJECTED
    created_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    decided_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    decided_at = Column(DateTime, nullable=True)
    decision_note = Column(Text, nullable=True)

    machine = relationship("Machine")
    author = relationship("User", foreign_keys=[created_by])
    decider = relationship("User", foreign_keys=[decided_by])
    work_order = relationship("WorkOrder", back_populates="recommendation", uselist=False)

class WorkOrder(Base):
    """Created only by approving a recommendation, at most once for each."""
    __tablename__ = "work_orders"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    number = Column(Integer, nullable=False, unique=True)
    recommendation_id = Column(String(36), ForeignKey("recommendations.id"), nullable=False, unique=True)
    status = Column(String(20), nullable=False, default="OPEN")  # OPEN, IN_PROGRESS, DONE, CANCELLED
    created_at = Column(DateTime, nullable=False, default=utcnow)
    completed_at = Column(DateTime, nullable=True)
    completion_note = Column(Text, nullable=True)

    recommendation = relationship("Recommendation", back_populates="work_order")

class SensorBaseline(Base):
    """What is normal for one sensor column of one machine, taken from a dataset a person called healthy."""
    __tablename__ = "sensor_baselines"

    machine_id = Column(String(36), ForeignKey("machines.id"), primary_key=True)
    metric = Column(String(200), primary_key=True)
    center = Column(Float, nullable=False)
    spread = Column(Float, nullable=False)
    reading_count = Column(Integer, nullable=False)
    dataset_id = Column(String(36), ForeignKey("sensor_datasets.id"), nullable=False)
    created_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)

class Anomaly(Base):
    __tablename__ = "anomalies"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    dataset_id = Column(String(36), ForeignKey("sensor_datasets.id"), nullable=False, index=True)
    metric = Column(String(200), nullable=False)
    kind = Column(String(20), nullable=False)  # OUT_OF_RANGE, SHIFTED
    start_label = Column(String(100), nullable=False)  # value of the file's first column
    end_label = Column(String(100), nullable=False)
    start_row = Column(Integer, nullable=False)
    peak = Column(Float, nullable=False)
    score = Column(Float, nullable=False)  # distance from the baseline in spreads

    dataset = relationship("SensorDataset", back_populates="anomalies")
