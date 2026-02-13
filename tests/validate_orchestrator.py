import asyncio
import logging
import sys
import os

# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from apex_sentinel.core.orchestrator import PentestOrchestrator

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("VALIDATION")

async def test_full_orchestration():
    # Use a safe target or localhost if available
    target = "scanme.nmap.org" 
    logger.info(f"🚀 Starting Full Orchestration Validation against {target}")
    
    orchestrator = PentestOrchestrator(target)
    
    # State tracking
    phases_executed = set()
    findings_collected = []
    logs_collected = []
    
    try:
        # Run full execution
        async for event in orchestrator.execute_full_pentest():
            event_type = event.get("type")
            
            if event_type == "progress":
                phase = event.get("phase")
                percent = event.get("percent")
                phases_executed.add(phase)
                print(f"➡️  [PHASE] {phase} ({percent}%)")
                
            elif event_type == "log":
                msg = event.get("message")
                logs_collected.append(msg)
                # print(f"   📝 {msg}")
                
            elif event_type == "finding":
                data = event.get("data", {})
                findings_collected.append(data)
                print(f"   ⚠️  [FINDING] {data.get('title')} ({data.get('severity')})")
                
            elif event_type == "stat":
                print(f"   📊 [STAT] {event.get('key')}: {event.get('value')}")

        # --- VALIDATION CHECKS ---
        print("\n" + "="*40)
        print("✅ VALIDATION RESULTS")
        print("="*40)

        # 1. Check Graph Compilation
        if orchestrator.all_findings is not None:
             print("✓ Graph state initialized")
        else:
             print("❌ Graph state failed")

        # 2. Check Core Phases
        core_phases = ["Reconnaissance", "Authentication", "Web Vulns", "Network Scan"]
        missing = [p for p in core_phases if p not in phases_executed]
        
        if not missing:
            print("✓ All core phases executed")
        else:
            print(f"❌ Missing phases: {missing}")

        # 3. Check Results
        if len(logs_collected) > 0:
            print(f"✓ Execution logs captured ({len(logs_collected)} events)")
        else:
            print("❌ No logs captured")

        # 4. Check Findings (scanme.nmap.org usually has open ports)
        if len(findings_collected) > 0:
            print(f"✓ Findings detected ({len(findings_collected)} items)")
        else:
            print("⚠ No findings detected (Verify target is reachable)")

        # 5. Completion
        if "Complete" in phases_executed:
            print("✓ Workflow reached completion")
        else:
            print("❌ Workflow did not complete successfully")

    except Exception as e:
        logger.error(f"❌ Orchestration failed with error: {e}")
        raise

if __name__ == "__main__":
    asyncio.run(test_full_orchestration())
