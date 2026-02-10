#!/bin/bash

################################################################################
#              FIX: Missing Settings Attributes Error                          #
################################################################################

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║     FIX: Missing Settings Attributes                       ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

if [ ! -f "apex_sentinel/core/config.py" ]; then
    echo -e "${RED}✗ ERROR: apex_sentinel/core/config.py not found!${NC}"
    exit 1
fi

echo -e "${YELLOW}Patching config.py with missing attributes...${NC}"
echo ""

# Backup
cp apex_sentinel/core/config.py apex_sentinel/core/config.py.backup-attributes
echo -e "${GREEN}✓ Backed up config.py${NC}"

# Create the fixed version with all needed attributes
cat > "apex_sentinel/core/config.py" << 'CONFIGEOF'
"""
Apex Sentinel Configuration Management

Uses Pydantic v2 with proper settings handling.
"""

from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from pathlib import Path


class Settings(BaseSettings):
    """
    Application settings loaded from environment and .env file.
    
    Pydantic v2 compatible configuration with proper extra field handling.
    """
    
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
    
    # Paths
    base_dir: Path = Path(__file__).parent.parent.parent
    data_dir: Path = Path.home() / ".apex_sentinel" / "data"
    tools_dir: Path = Path.home() / ".apex_sentinel" / "tools"
    
    # Pydantic v2 configuration - THIS IS THE KEY FIX
    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # ← THIS FIXES THE ERROR - ignores unknown env vars
    )
    
    def __init__(self, **data):
        """Initialize settings and create required directories."""
        super().__init__(**data)
        # Ensure data directories exist
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.tools_dir.mkdir(parents=True, exist_ok=True)


# Create global settings instance
try:
    settings = Settings()
except Exception as e:
    print(f"ERROR: Failed to load settings: {e}")
    print("\nYour .env file needs these variables (at minimum):")
    print("  DATABASE_URL=sqlite:///apex_sentinel.db")
    print("  LOG_LEVEL=INFO")
    raise
CONFIGEOF

echo -e "${GREEN}✓ Patched config.py with all attributes${NC}"
echo ""

# Test
echo -e "${YELLOW}Testing...${NC}"
if python -c "from apex_sentinel.core.config import settings; print(f'✓ Settings loads correctly'); print(f'✓ max_requests_per_minute = {settings.max_requests_per_minute}')" 2>/dev/null; then
    echo ""
    echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║                  ✓ FIX APPLIED ✓                           ║${NC}"
    echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    echo "Now run:"
    echo "  python -m apex_sentinel.cli.main test"
else
    echo -e "${RED}✗ Something went wrong${NC}"
    exit 1
fi
