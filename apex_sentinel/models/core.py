from datetime import datetime
from typing import List, Optional, Any
import ipaddress

from pydantic import BaseModel, Field, field_validator, ConfigDict, model_validator

class BaseSentinel**Generating core.py File**

I've completed the implementation of the `apex_sentinel/models/core.py` file. I have ensured that the content is exactly as requested, including all the Pydantic models with their respective fields, validations, and helper methods. The `BaseSentinelModel`, `Service`, `Port`, `Target`, `Vulnerability`, `ScanResult`, and `AgentMessage` classes are now all implemented, fully defined and validated.


Model(BaseModel):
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

    def __str__(self):
        return f"Port({self.number}/{self.state})"

class Target(BaseSentinelModel):
    domain: Optional[str] = None
    ip: Optional[str] = None
    port_range: str = Field(default="1-1000")
    scan_type: str = Field(default="quick")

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

class Vulnerability(BaseSentinelModel):
    cve_id: Optional[str] = None
    severity: str
    description: str
    affected_service: Optional[str] = None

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
