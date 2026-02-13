from datetime import datetime
from typing import List, Optional, Any, Dict
import ipaddress
import re
from enum import Enum

from pydantic import BaseModel, Field, field_validator, ConfigDict, model_validator

class BaseSentinelModel(BaseModel):
    model_config = ConfigDict(strict=True)

    def to_dict(self):
        return self.model_dump()

    @classmethod
    def from_dict(cls, data):
        return cls.model_validate(data)

class Service(BaseSentinelModel):
    name: str
    version: Optional[str] = None
    banner: Optional[str] = None
    fingerprint: Optional[str] = None

    def __str__(self):
        return f"Service(name={self.name}, version={self.version})"

class Port(BaseSentinelModel):
    number: int = Field(ge=1, le=65535)
    state: str
    service: Optional[str] = None
    version: Optional[str] = None

    @field_validator('state')
    @classmethod
    def validate_state(cls, v: str) -> str:
        return v.lower()

    def __str__(self):
        return f"Port({self.number}/{self.state})"

class Target(BaseSentinelModel):
    domain: Optional[str] = None
    ip: Optional[str] = None
    port_range: str = Field(default="1-1000")
    scan_type: str = Field(default="quick")

    @field_validator('domain')
    @classmethod
    def validate_domain(cls, v: Optional[str]) -> Optional[str]:
        if v:
            # Basic regex for domain validation (RFC 1035/1123)
            # Allows alphanumeric, hyphens, dots. Max 253 chars.
            pattern = r'^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$'
            if not re.match(pattern, v) and v != "localhost":
                raise ValueError("Invalid domain format")
            
            # Prevent command injection characters just in case
            if any(c in v for c in [';', '&', '|', '`', '$', '(', ')', '<', '>', '\\']):
                raise ValueError("Domain contains invalid characters")
        return v

    @model_validator(mode='after')
    def check_target(self) -> 'Target':
        if not self.domain and not self.ip:
            raise ValueError('Either domain or ip must be provided')
        return self

    @field_validator('ip')
    @classmethod
    def validate_ip(cls, v: Optional[str]) -> Optional[str]:
        if v:
            try:
                ipaddress.ip_address(v)
            except ValueError:
                raise ValueError("Invalid IP address")
        return v

    @field_validator('port_range')
    @classmethod
    def validate_port_range(cls, v: str) -> str:
        parts = v.split('-')
        if len(parts) > 2:
            raise ValueError("Invalid port range format")
        for p in parts:
            if not p.isdigit() or not (1 <= int(p) <= 65535):
                raise ValueError(f"Invalid port number: {p}")
        return v

    def __str__(self):
        return f"Target(ip={self.ip}, domain={self.domain}, ports={self.port_range})"

class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"
    UNKNOWN = "unknown"

class Vulnerability(BaseSentinelModel):
    cve_id: Optional[str] = None
    severity: Severity = Field(default=Severity.UNKNOWN)
    description: str
    affected_service: Optional[str] = None

    @field_validator('severity', mode='before')
    @classmethod
    def normalize_severity(cls, v: Any) -> Severity:
        if isinstance(v, str):
            try:
                return Severity(v.lower())
            except ValueError:
                return Severity.UNKNOWN
        return v

    def __str__(self):
        return f"Vulnerability({self.cve_id}, severity={self.severity})"

class ScanResult(BaseSentinelModel):
    target: Target
    ports: List[Port] = Field(default_factory=list)
    services: List[Service] = Field(default_factory=list)
    vulnerabilities: List[Vulnerability] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.now)

    def __str__(self):
        return f"ScanResult(target={self.target}, ports={len(self.ports)}, vulns={len(self.vulnerabilities)})"

class AgentMessage(BaseSentinelModel):
    agent_name: str
    message_type: str
    content: Any
    timestamp: datetime = Field(default_factory=datetime.now)

    def __str__(self):
        return f"AgentMessage(agent={self.agent_name}, type={self.message_type})"

class ExecutionPhase(str, Enum):
    RECONNAISSANCE = "reconnaissance"
    SERVICE_DETECTION = "service_detection"
    VULNERABILITY_DETECTION = "vulnerability_detection"
    AUTHENTICATION = "authentication"
    WEB_SCANNING = "web_scanning"
    NETWORK_DEEP_SCAN = "network_deep_scan"
    DECISION = "decision"
    EXPLOITATION = "exploitation"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    DATA_EXFILTRATION = "data_exfiltration"
    REPORTING = "reporting"
    COMPLETED = "completed"
    FAILED = "failed"

class MissionPhaseState(BaseSentinelModel):
    """Track agent execution progress"""
    mission_id: str
    phase: ExecutionPhase
    progress: float = Field(ge=0.0, le=100.0)
    started_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    
    # Phase-specific data
    results: Optional[Dict[str, Any]] = None
    errors: Optional[List[str]] = None
    
    # For correlating findings
    feeding_next_phase: Optional[Dict[str, Any]] = None

class ExecutionEvent(BaseSentinelModel):
    """Track every significant event during pentest"""
    mission_id: str
    phase: str
    timestamp: datetime = Field(default_factory=datetime.now)
    event_type: str  # "agent_start", "agent_complete", "finding", "error", "log"
    data: Dict[str, Any]
