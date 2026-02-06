import asyncio
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("IntegrityCheck")

async def check_integrity():
    errors = []
    
    logger.info("--- Starting System Integrity Check ---")

    # 1. Check Models
    try:
        from apex_sentinel.models import Target, Vulnerability, Severity
        t = Target(ip="127.0.0.1", port_range="80")
        v = Vulnerability(title="Test", severity=Severity.HIGH)
        logger.info("✅ Models: Import and instantiation successful")
    except Exception as e:
        errors.append(f"Models Error: {e}")

    # 2. Check Tools Registry
    try:
        from apex_sentinel.tools import registry
        tools = registry.list_tools()
        if not tools:
            logger.warning("⚠️ Tools: Registry is empty (might need manual registration or auto-discovery)")
        else:
            logger.info(f"✅ Tools: Registry loaded {len(tools)} tools: {tools}")
    except Exception as e:
        errors.append(f"Tools Registry Error: {e}")

    # 3. Check Agents Imports
    agents = [
        "attacker_agent", "explorer_agent", "scanner_agent", 
        "stealth_agent", "remediator_agent", "quantum_agent"
    ]
    for agent in agents:
        try:
            module = __import__(f"apex_sentinel.agents.{agent.split('_')[0]}", fromlist=[agent])
            if hasattr(module, agent):
                logger.info(f"✅ Agent: {agent} imported successfully")
            else:
                errors.append(f"Agent Error: {agent} not found in module")
        except Exception as e:
            errors.append(f"Agent Import Error ({agent}): {e}")

    # 4. Check Sandbox
    try:
        from apex_sentinel.sandbox import MirageGenerator, DockerSandboxManager
        m = MirageGenerator()
        logger.info("✅ Sandbox: Modules imported successfully")
    except Exception as e:
        errors.append(f"Sandbox Error: {e}")

    # Summary
    if errors:
        logger.error("❌ Integrity Check Failed with errors:")
        for err in errors:
            logger.error(f"  - {err}")
        sys.exit(1)
    else:
        logger.info("✨ All Integrity Checks Passed ✨")

if __name__ == "__main__":
    asyncio.run(check_integrity())
