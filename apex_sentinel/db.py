import os
from datetime import datetime

try:
    from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey, Text, Boolean, Float, JSON
    from sqlalchemy.orm import declarative_base, sessionmaker, relationship
    SQLALCHEMY_AVAILABLE = True
except ImportError:
    SQLALCHEMY_AVAILABLE = False
    # Dummy classes to prevent NameError before runtime check
    Base = object
    Column = Integer = String = DateTime = ForeignKey = Text = Boolean = Float = JSON = lambda *a, **k: None
    relationship = lambda *a, **k: None
    declarative_base = lambda: object

if SQLALCHEMY_AVAILABLE:
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./apex_sentinel.db")
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base = declarative_base()
else:
    Base = object

class User(Base):
    if SQLALCHEMY_AVAILABLE:
        __tablename__ = "users"
        id = Column(Integer, primary_key=True, index=True)
        username = Column(String, unique=True, index=True)
        hashed_password = Column(String)
        is_active = Column(Boolean, default=True)
        created_at = Column(DateTime, default=datetime.utcnow)
        
        scans = relationship("Scan", back_populates="user")

class Target(Base):
    if SQLALCHEMY_AVAILABLE:
        __tablename__ = "targets"
        id = Column(Integer, primary_key=True, index=True)
        ip = Column(String, index=True, nullable=True)
        domain = Column(String, index=True, nullable=True)
        created_at = Column(DateTime, default=datetime.utcnow)
        scans = relationship("Scan", back_populates="target")

class Scan(Base):
    if SQLALCHEMY_AVAILABLE:
        __tablename__ = "scans"
        id = Column(Integer, primary_key=True, index=True)
        uuid = Column(String, unique=True, index=True)
        target_id = Column(Integer, ForeignKey("targets.id"))
        user_id = Column(Integer, ForeignKey("users.id"))
        status = Column(String, default="pending")
        created_at = Column(DateTime, default=datetime.utcnow)
        completed_at = Column(DateTime, nullable=True)
        
        user = relationship("User", back_populates="scans")
        target = relationship("Target", back_populates="scans")
        findings = relationship("Finding", back_populates="scan")
        phase_states = relationship("DBMissionPhaseState", back_populates="scan")
        events = relationship("DBExecutionEvent", back_populates="scan")

class Finding(Base):
    if SQLALCHEMY_AVAILABLE:
        __tablename__ = "findings"
        id = Column(Integer, primary_key=True, index=True)
        scan_id = Column(Integer, ForeignKey("scans.id"))
        title = Column(String)
        severity = Column(String)
        description = Column(Text)
        cve_id = Column(String, nullable=True)
        location = Column(String, nullable=True)
        tool_source = Column(String, nullable=True)
        raw_output = Column(Text, nullable=True)
        created_at = Column(DateTime, default=datetime.utcnow)
        
        scan = relationship("Scan", back_populates="findings")

class DBMissionPhaseState(Base):
    if SQLALCHEMY_AVAILABLE:
        __tablename__ = "mission_phase_states"
        id = Column(Integer, primary_key=True, index=True)
        scan_id = Column(Integer, ForeignKey("scans.id"))
        phase = Column(String)
        progress = Column(Float)
        started_at = Column(DateTime, default=datetime.utcnow)
        completed_at = Column(DateTime, nullable=True)
        results = Column(JSON, nullable=True)
        errors = Column(JSON, nullable=True)
        feeding_next_phase = Column(JSON, nullable=True)
        
        scan = relationship("Scan", back_populates="phase_states")

class DBExecutionEvent(Base):
    if SQLALCHEMY_AVAILABLE:
        __tablename__ = "execution_events"
        id = Column(Integer, primary_key=True, index=True)
        scan_id = Column(Integer, ForeignKey("scans.id"))
        phase = Column(String)
        timestamp = Column(DateTime, default=datetime.utcnow)
        event_type = Column(String)
        data = Column(JSON)
        
        scan = relationship("Scan", back_populates="events")

def init_db():
    if SQLALCHEMY_AVAILABLE:
        Base.metadata.create_all(bind=engine)
    else:
        print("⚠️ SQLAlchemy not installed. Database features disabled.")

def get_db():
    if SQLALCHEMY_AVAILABLE:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
    else:
        yield None
