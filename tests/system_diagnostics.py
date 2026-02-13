import asyncio
import logging
import os
import sys
import shutil
from datetime import datetime

# Ensure the project root is in the path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("DIAGNOSTICS")

async def test_imports():
    logger.info("--- 1. Testing Module Imports ---")
    modules = [
        "apex_sentinel.api.server",
        "apex_sentinel.db",
        "apex_sentinel.models.core",
        "apex_sentinel.tools.base",
        "apex_sentinel.tools.registry",
        "apex_sentinel.tools.shell",
        "apex_sentinel.tools.network.nmap",
        "apex_sentinel.tools.web.httpx",
        "apex_sentinel.tools.web.nuclei",
        "apex_sentinel.tools.web.skipfish",
        "apex_sentinel.tools.web.subfinder",
        "apex_sentinel.utils.rate_limit"
    ]
    
    failed = []
    for mod in modules:
        try:
            __import__(mod)
            logger.info(f"✅ Imported {mod}")
        except ImportError as e:
            logger.error(f"❌ Failed to import {mod}: {e}")
            failed.append(mod)
        except Exception as e:
            logger.error(f"❌ Error importing {mod}: {e}")
            failed.append(mod)
    
    if failed:
        logger.error("Import tests failed.")
        return False
    return True

async def test_database():
    logger.info("\n--- 2. Testing Database Persistence ---")
    try:
        from apex_sentinel.db import init_db, SessionLocal, User, engine
        
        # Initialize tables
        init_db()
        logger.info("✅ Database tables initialized")
        
        # Test Write
        db = SessionLocal()
        test_user = "diagnostic_test_user"
        
        # Cleanup previous runs
        existing = db.query(User).filter(User.username == test_user).first()
        if existing:
            db.delete(existing)
            db.commit()
            
        new_user = User(username=test_user, hashed_password="test_password_hash")
        db.add(new_user)
        db.commit()
        logger.info(f"✅ Created test user: {test_user}")
        
        # Test Read
        retrieved = db.query(User).filter(User.username == test_user).first()
        if retrieved:
            logger.info(f"✅ Retrieved test user ID: {retrieved.id}")
        else:
            logger.error("❌ Failed to retrieve test user")
            return False
            
        # Cleanup
        db.delete(retrieved)
        db.commit()
        db.close()
        return True
        
    except Exception as e:
        logger.error(f"❌ Database test failed: {e}")
        return False

async def test_tools():
    logger.info("\n--- 3. Testing Tool Registry & Binaries ---")
    try:
        from apex_sentinel.tools.registry import registry
        
        tools = registry.list_tools()
        logger.info(f"Registered Tools: {', '.join(tools)}")
        
        if not tools:
            logger.error("❌ No tools registered!")
            return False

        # 1. Test Shell Tool (Live Execution)
        shell = registry.get("shell")
        if shell:
            logger.info("Testing ShellTool execution...")
            result = await shell.execute("echo 'Apex Sentinel Live'")
            if "Apex Sentinel Live" in result.get("stdout", ""):
                logger.info("✅ ShellTool executed successfully")
                logger.info(f"   CWD: {result.get('cwd')}")
            else:
                logger.error(f"❌ ShellTool failed: {result}")
        
        # 2. Check External Binaries for other tools
        external_tools = {
            "nmap": "nmap",
            "nuclei": "nuclei",
            "httpx": "httpx",
            "subfinder": "subfinder",
            "skipfish": "skipfish",
            "metasploit": "msfconsole"
        }
        
        for tool_name, binary in external_tools.items():
            tool = registry.get(tool_name)
            if tool:
                path = shutil.which(binary)
                if path:
                    logger.info(f"✅ {tool_name.capitalize()}: Binary found at {path}")
                else:
                    logger.warning(f"⚠️  {tool_name.capitalize()}: Binary '{binary}' NOT found in PATH. Tool will fail at runtime.")
            else:
                logger.warning(f"⚠️  {tool_name} is not registered in registry.py")

        return True

    except Exception as e:
        logger.error(f"❌ Tool test failed: {e}")
        return False

async def main():
    print("========================================")
    print("   APEX SENTINEL SYSTEM DIAGNOSTICS     ")
    print("========================================")
    
    imports_ok = await test_imports()
    db_ok = await test_database()
    tools_ok = await test_tools()
    
    print("\n========================================")
    if imports_ok and db_ok and tools_ok:
        print("✅ SYSTEM STATUS: OPERATIONAL")
        print("   You can start the server with: uvicorn apex_sentinel.api.server:app --reload")
    else:
        print("❌ SYSTEM STATUS: ISSUES DETECTED")
        print("   Check the logs above for details.")
    print("========================================")

if __name__ == "__main__":
    asyncio.run(main())
