from typing import Optional
from pathlib import Path
from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Paths
    output_dir: Path = Path("./output")
    log_level: str = "INFO"
    
    # API Keys (loaded from .env)
    openai_api_key: Optional[SecretStr] = None
    anthropic_api_key: Optional[SecretStr] = None
    groq_api_key: Optional[SecretStr] = None
    
    # Tool paths
    nmap_path: str = "nmap"
    nuclei_path: str = "nuclei"
    subfinder_path: str = "subfinder"
    httpx_path: str = "httpx"
    
    # Rate Limiting
    max_requests_per_minute: int = 60
    
    # Metasploit Settings
    msf_host: str = "127.0.0.1"
    msf_port: int = 55553
    msf_password: SecretStr = SecretStr("apex_sentinel")
    msf_ssl: bool = False
    
    # Sandbox settings
    sandbox_mode: str = "docker"  # docker, local, mirage, external, live, none
    docker_network: str = "apex_sentinel_net"
    
    # External sandbox settings (when sandbox_mode="external")
    external_connection_type: Optional[str] = None  # ssh, api, vpn
    external_host: Optional[str] = None
    external_username: Optional[str] = None
    external_password: Optional[SecretStr] = None
    external_key_file: Optional[str] = None
    external_allowed_networks: Optional[str] = None  # comma-separated
    external_verification_marker: Optional[str] = "/etc/SANDBOX_ENVIRONMENT"
    
    # Live attack mode settings (when sandbox_mode="live")
    # WARNING: This mode disables ALL safety protocols
    # Only use in completely air-gapped R&D environments
    live_authorization_file: Optional[str] = None  # Path to signed authorization
    live_network_interface: Optional[str] = None   # Interface to verify
    live_kill_switch_port: int = 9999              # Emergency shutdown port
    live_telemetry_endpoint: Optional[str] = None  # Defensive system endpoint
    live_learning_api: Optional[str] = None        # Bidirectional learning endpoint
    
    @field_validator("sandbox_mode")
    @classmethod
    def validate_sandbox_mode(cls, v: str) -> str:
        valid_modes = ["docker", "local", "mirage", "external", "live", "none"]
        if v not in valid_modes:
            raise ValueError(f"Invalid sandbox mode: {v}. Must be one of {valid_modes}")
        return v

    @field_validator("nmap_path", "nuclei_path", "subfinder_path", "httpx_path")
    @classmethod
    def validate_tool_path(cls, v: str) -> str:
        # Prevent empty paths or obviously dangerous ones
        if not v or v.strip() == "":
            raise ValueError("Tool path cannot be empty")
        if ";" in v or "&&" in v or "|" in v:
            raise ValueError("Tool path contains invalid characters")
        return v

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
