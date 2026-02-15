"""
Apex Sentinel Configuration Management

Real settings for API keys, tools, and penetration testing configuration.
"""

from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from pathlib import Path
from typing import Optional, List, Dict

# Determine the project root (assuming config.py is in apex_sentinel/core/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """
    Application settings with real API configuration.
    """
    
    # =========================================================================
    # CORE APPLICATION SETTINGS
    # =========================================================================
    
    # Database Configuration
    database_url: str = "sqlite:///apex_sentinel.db"
    
    # Logging Configuration
    log_level: str = "INFO"
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Flask Configuration
    flask_debug: bool = False
    flask_host: str = "0.0.0.0"
    flask_port: int = 5000
    
    # Docker Configuration
    docker_enabled: bool = True
    docker_network: str = "apex_sentinel_net"
    
    # Execution Configuration
    max_workers: int = 4
    timeout_seconds: int = 300
    max_requests_per_minute: int = 60
    
    # =========================================================================
    # AI API CONFIGURATION (Claude, OpenRouter, etc.)
    # =========================================================================
    
    # AI Provider Selection (auto-detected if None)
    ai_provider: Optional[str] = None  # "claude", "openrouter", "ollama", "custom", "gemini"
    
    # Claude/Anthropic API
    claude_api_key: Optional[str] = None
    claude_model: str = "claude-3-5-sonnet-20241022"
    claude_max_tokens: int = 2048
    
    # OpenRouter API (alternative/additional)
    openrouter_api_key: Optional[str] = None
    openrouter_model: str = "openrouter/claude-3-5-sonnet"
    
    # Custom API Configuration
    custom_api_url: Optional[str] = None
    custom_api_key: Optional[str] = None
    custom_api_model: str = "gpt-4-turbo"
    custom_api_endpoint: Optional[str] = None  # NEW: Custom endpoint URL
    custom_api_timeout: int = 30  # NEW: Custom endpoint timeout
    
    # Ollama Configuration (Local)
    ollama_enabled: bool = False
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3"
    
    # Gemini Configuration
    gemini_api_key: Optional[str] = None
    gemini_safety_settings: List[Dict[str, str]] = [
        {'category': 'HARM_CATEGORY_HARASSMENT', 'threshold': 'BLOCK_NONE'},
        {'category': 'HARM_CATEGORY_HATE_SPEECH', 'threshold': 'BLOCK_NONE'},
        {'category': 'HARM_CATEGORY_SEXUALLY_EXPLICIT', 'threshold': 'BLOCK_NONE'},
        {'category': 'HARM_CATEGORY_DANGEROUS_CONTENT', 'threshold': 'BLOCK_NONE'},
    ]
    
    # Tor Network Configuration
    tor_enabled: bool = False
    tor_socks_proxy: str = "socks5://127.0.0.1:9050"

    # System Configuration
    root_password: str = "toor"

    # =========================================================================
    # SECURITY TOOL CONFIGURATION
    # =========================================================================
    
    # Nmap settings
    nmap_enabled: bool = True
    nmap_path: str = "/usr/bin/nmap"
    nmap_timeout: int = 300
    
    # Nuclei settings (vulnerability scanner)
    nuclei_enabled: bool = False
    nuclei_path: str = "/root/nuclei"
    nuclei_templates_path: str = "/root/nuclei-templates"
    
    # Metasploit settings
    metasploit_enabled: bool = False
    metasploit_host: str = "localhost"
    metasploit_port: int = 55553
    metasploit_password: Optional[str] = None
    
    # =========================================================================
    # SCANNING CONFIGURATION
    # =========================================================================
    
    # Scan behavior
    scan_timeout: int = 600
    max_concurrent_scans: int = 2
    save_scan_results: bool = True
    
    # Target validation
    allow_private_ips: bool = True
    allow_localhost: bool = False
    
    # =========================================================================
    # DIRECTORIES AND PATHS
    # =========================================================================
    
    base_dir: Path = Path(__file__).parent.parent.parent
    data_dir: Path = Path.home() / ".apex_sentinel" / "data"
    tools_dir: Path = Path.home() / ".apex_sentinel" / "tools"
    results_dir: Path = Path.home() / ".apex_sentinel" / "results"
    
    # =========================================================================
    # PYDANTIC V2 CONFIGURATION
    # =========================================================================
    
    model_config = ConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),  # Use absolute path to project root .env
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )
    
    def __init__(self, **data):
        """Initialize settings and create required directories."""
        super().__init__(**data)
        # Ensure all directories exist
        for directory in [self.data_dir, self.tools_dir, self.results_dir]:
            directory.mkdir(parents=True, exist_ok=True)
    
    def get_model(self, provider: str) -> str:
        """Get the model for a given provider with fallback defaults."""
        defaults = {
            "claude": "claude-3-5-sonnet-20241022",
            "openrouter": "openrouter/claude-3-5-sonnet",
            "ollama": "llama3",
            "custom": "gpt-4-turbo",
            "gemini": "gemini-pro"
        }
        
        if provider == "claude":
            return self.claude_model or defaults["claude"]
        elif provider == "openrouter":
            return self.openrouter_model or defaults["openrouter"]
        elif provider == "ollama":
            return self.ollama_model or defaults["ollama"]
        elif provider == "custom":
            return self.custom_api_model or defaults["custom"]
        elif provider == "gemini":
            return defaults["gemini"]  # Gemini uses fixed model in URL
        else:
            return ""
    
    async def auto_detect_llm(self) -> Optional[str]:
        """Auto-detect local LLM availability. Returns provider name if detected."""
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    self.ollama_base_url + "/api/tags", 
                    timeout=aiohttp.ClientTimeout(total=2)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        if data.get("models"):
                            return "ollama"
        except:
            pass
        return None
    
    @property
    def has_ai_configured(self) -> bool:
        """Check if AI API is configured."""
        return bool(
            self.claude_api_key or 
            self.openrouter_api_key or 
            (self.custom_api_url and self.custom_api_key) or
            self.ollama_enabled or 
            self.gemini_api_key or
            self.ai_provider == "ollama"
        )
    
    @property
    def has_nmap(self) -> bool:
        """Check if nmap is available."""
        if not self.nmap_enabled:
            return False
        return Path(self.nmap_path).exists()
    
    @property
    def has_nuclei(self) -> bool:
        """Check if nuclei is available."""
        if not self.nuclei_enabled:
            return False
        return Path(self.nuclei_path).exists()
    
    @property
    def msf_password(self) -> Optional[str]:
        """Alias for metasploit_password for backward compatibility."""
        return self.metasploit_password

    @property
    def msf_host(self) -> str:
        """Alias for metasploit_host."""
        return self.metasploit_host

    @property
    def msf_port(self) -> int:
        """Alias for metasploit_port."""
        return self.metasploit_port

    @property
    def msf_ssl(self) -> bool:
        """Default SSL setting for Metasploit RPC."""
        return True

    def get_configured_tools(self) -> dict:
        """Get list of configured and available tools."""
        tools = {
            'nmap': self.has_nmap,
            'nuclei': self.has_nuclei,
            'metasploit': self.metasploit_enabled,
        }
        return {k: v for k, v in tools.items() if v}


# Create global settings instance
try:
    settings = Settings()
except Exception as e:
    print(f"ERROR: Failed to load settings: {e}")
    print("\nYour .env file needs at least:")
    print("  DATABASE_URL=sqlite:///apex_sentinel.db")
    print("  LOG_LEVEL=INFO")
    print("\nOptional for AI features:")
    print("  CLAUDE_API_KEY=your_api_key_here")
    print("  OPENROUTER_API_KEY=your_api_key_here")
    print("  OLLAMA_ENABLED=true")
    raise
