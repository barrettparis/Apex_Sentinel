import os
import subprocess
from typing import Dict, Any

class Settings:
    def __init__(self):
        self.ai_provider = os.getenv("AI_PROVIDER", "openai")
        self.claude_api_key = os.getenv("CLAUDE_API_KEY", "")
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY", "")
        self.custom_api_url = os.getenv("CUSTOM_API_URL", "")
        self.custom_api_key = os.getenv("CUSTOM_API_KEY", "")
        self.custom_api_model = os.getenv("CUSTOM_API_MODEL", "gpt-3.5-turbo")
        self.ollama_enabled = os.getenv("OLLAMA_ENABLED", "false").lower() == "true"
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama2")
        self.ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.tor_enabled = os.getenv("TOR_ENABLED", "false").lower() == "true"
        self.tor_socks_proxy = os.getenv("TOR_SOCKS_PROXY", "socks5://127.0.0.1:9050")
        self.nmap_enabled = os.getenv("NMAP_ENABLED", "true").lower() == "true"
        self.nuclei_enabled = os.getenv("NUCLEI_ENABLED", "true").lower() == "true"
        self.metasploit_enabled = os.getenv("METASPLOIT_ENABLED", "false").lower() == "true"
        self.nmap_path = os.getenv("NMAP_PATH", "nmap")
        self.nuclei_path = os.getenv("NUCLEI_PATH", "nuclei")
        self.metasploit_path = os.getenv("METASPLOIT_PATH", "msfconsole")
        self.scan_timeout = int(os.getenv("SCAN_TIMEOUT", "300"))
        self.max_concurrent_scans = int(os.getenv("MAX_CONCURRENT_SCANS", "5"))
        self.flask_debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
        self.flask_host = os.getenv("FLASK_HOST", "0.0.0.0")
        self.flask_port = int(os.getenv("FLASK_PORT", "5000"))
    
    def get_ai_config(self) -> Dict[str, Any]:
        """Get AI configuration"""
        return {
            "provider": self.ai_provider,
            "claude_api_key": self.claude_api_key,
            "openrouter_api_key": self.openrouter_api_key,
            "custom_api_url": self.custom_api_url,
            "custom_api_key": self.custom_api_key,
            "custom_api_model": self.custom_api_model,
            "ollama_enabled": self.ollama_enabled,
            "ollama_model": self.ollama_model,
            "ollama_base_url": self.ollama_base_url
        }
    
    def get_configured_tools(self) -> Dict[str, bool]:
        """Get configured tools"""
        return {
            "nmap": self.nmap_enabled,
            "nuclei": self.nuclei_enabled,
            "metasploit": self.metasploit_enabled
        }
    
    def has_ai_configured(self) -> bool:
        """Check if AI is configured"""
        return bool(self.claude_api_key or self.openrouter_api_key or 
                   (self.custom_api_url and self.custom_api_key) or 
                   self.ollama_enabled)
    
    def has_nmap(self) -> bool:
        """Check if nmap is available"""
        try:
            subprocess.run([self.nmap_path, "--version"], capture_output=True, check=True)
            return True
        except:
            return False
    
    def has_nuclei(self) -> bool:
        """Check if nuclei is available"""
        try:
            subprocess.run([self.nuclei_path, "-version"], capture_output=True, check=True)
            return True
        except:
            return False
    
    def get_model(self, provider: str) -> str:
        """Get model for provider"""
        if provider == "claude":
            return self.claude_model
        elif provider == "openrouter":
            return self.openrouter_model
        elif provider == "custom":
            return self.custom_api_model
        elif provider == "ollama":
            return self.ollama_model
        return "gpt-3.5-turbo"

settings = Settings()
