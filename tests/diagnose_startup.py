import sys
import os
import logging
import traceback

# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DIAGNOSE")

def check_imports():
    logger.info("--- Checking Imports ---")
    modules = [
        "fastapi", "uvicorn", "sqlalchemy", "aiohttp", "langgraph",
        "apex_sentinel.api.server",
        "apex_sentinel.core.orchestrator",
        "apex_sentinel.agents.recon"
    ]
    
    for mod in modules:
        try:
            __import__(mod)
            logger.info(f"✅ {mod} imported")
        except ImportError as e:
            logger.error(f"❌ Import Error ({mod}): {e}")
            return False
        except Exception as e:
            logger.error(f"❌ Unexpected Error ({mod}): {e}")
            traceback.print_exc()
            return False
    return True

if __name__ == "__main__":
    logger.info("Starting Diagnostic Check...")
    if check_imports():
        logger.info("\n✅ All imports successful. Attempting dry-run of DB init...")
        try:
            from apex_sentinel.db import init_db
            init_db()
            logger.info("✅ Database initialized successfully")
        except Exception as e:
            logger.error(f"❌ Database Init Failed: {e}")
            traceback.print_exc()
            sys.exit(1)
            
        logger.info("\n✅ System appears healthy.")
    else:
        logger.error("\n❌ Startup diagnosis failed. Fix the errors above.")
        sys.exit(1)
