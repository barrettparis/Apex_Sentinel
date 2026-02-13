import asyncio
import aiohttp
import subprocess
import time
import sys
import os
import json
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("SYSTEM_TEST")

API_URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000"
TARGET = "scanme.nmap.org"  # Safe target for testing

async def wait_for_server():
    """Poll /health endpoint until server is ready"""
    logger.info("Waiting for API server...")
    async with aiohttp.ClientSession() as session:
        for _ in range(30):
            try:
                async with session.get(f"{API_URL}/health") as resp:
                    if resp.status == 200:
                        logger.info("✅ Server is UP")
                        return True
            except:
                await asyncio.sleep(1)
    return False

async def run_test():
    # 1. Start Server
    logger.info("🚀 Starting Apex Sentinel Server...")
    server_process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apex_sentinel.api.server:app", "--port", "8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    try:
        if not await wait_for_server():
            logger.error("❌ Server failed to start")
            return

        async with aiohttp.ClientSession() as session:
            # 2. Register/Login
            logger.info("🔑 Authenticating...")
            # Try login first (in case user exists from prev run)
            token = None
            async with session.post(f"{API_URL}/token", data={"username": "admin", "password": "password"}) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    token = data["access_token"]
                else:
                    # Register
                    async with session.post(f"{API_URL}/register", json={"username": "admin", "password": "password"}) as reg_resp:
                        if reg_resp.status == 200:
                            data = await reg_resp.json()
                            token = data["access_token"]
            
            if not token:
                logger.error("❌ Authentication failed")
                return
            
            headers = {"Authorization": f"Bearer {token}"}
            logger.info("✅ Authenticated")

            # 3. Start Mission
            logger.info(f"🎯 Starting Mission against {TARGET}...")
            payload = {
                "target": TARGET,
                "description": "Automated System Test",
                "selected_tools": ["nmap", "nuclei"],
                "mode": "Quick Scan"
            }
            
            async with session.post(f"{API_URL}/missions/", json=payload, headers=headers) as resp:
                if resp.status != 200:
                    logger.error(f"❌ Failed to start mission: {await resp.text()}")
                    return
                data = await resp.json()
                mission_id = data["mission_id"]
                logger.info(f"✅ Mission Started: {mission_id}")

            # 4. Monitor via WebSocket
            logger.info("📡 Connecting to WebSocket...")
            async with session.ws_connect(f"{WS_URL}/ws/missions/{mission_id}") as ws:
                logger.info("✅ WebSocket Connected. Monitoring events...")
                
                start_time = time.time()
                phases_seen = set()
                findings_count = 0
                
                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        data = json.loads(msg.data)
                        
                        if data.get("type") == "progress":
                            phase = data.get("phase")
                            percent = data.get("percent")
                            if phase not in phases_seen:
                                logger.info(f"➡️  Phase: {phase} ({percent}%)")
                                phases_seen.add(phase)
                                
                        elif data.get("type") == "finding":
                            findings_count += 1
                            f = data.get("data")
                            logger.info(f"⚠️  Finding: {f.get('title')} ({f.get('severity')})")
                            
                        elif data.get("type") == "status" and data.get("status") == "completed":
                            logger.info("✅ Mission Completed!")
                            break
                            
                        # Timeout safety
                        if time.time() - start_time > 300: # 5 min timeout
                            logger.error("❌ Test timed out")
                            break
                    elif msg.type == aiohttp.WSMsgType.ERROR:
                        break

            # 5. Verify Results
            logger.info("📊 Verifying Report Data...")
            async with session.get(f"{API_URL}/api/reports/{mission_id}", headers=headers) as resp:
                if resp.status == 200:
                    report = await resp.json()
                    logger.info(f"✅ Report Retrieved. Total Findings: {len(report.get('vulnerabilities', []))}")
                    if len(report.get('vulnerabilities', [])) == findings_count:
                        logger.info("✅ Finding count matches")
                    else:
                        logger.warning("⚠️  Finding count mismatch (DB vs Stream)")
                else:
                    logger.error("❌ Failed to retrieve report")

    except Exception as e:
        logger.error(f"❌ Test Exception: {e}")
    finally:
        logger.info("🛑 Stopping Server...")
        server_process.terminate()
        server_process.wait()
        logger.info("✅ Test Complete")

if __name__ == "__main__":
    # Install requirements if needed (simplified check)
    try:
        import aiohttp
        import websockets
    except ImportError:
        print("Installing test dependencies...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "aiohttp", "websockets"])
    
    asyncio.run(run_test())
