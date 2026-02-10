import asyncio
import json
import logging
import uuid
import random
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, AsyncGenerator

from fastapi import FastAPI, WebSocket, HTTPException, Body
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api")

app = FastAPI(title="Apex Sentinel API")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- PATH SETUP ---
BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

# Ensure directories exist
TEMPLATE_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# --- MODELS ---
class MissionRequest(BaseModel):
    target: str
    mode: str = "docker"
    tool_params: Dict[str, Any] = {}

class ChatRequest(BaseModel):
    prompt: str

# --- MOCK MISSION MANAGER ---
# This simulates the backend logic to make the UI interactive immediately
class MockMissionManager:
    def __init__(self):
        self.active_missions = {}

    async def start_mission(self, target: str):
        mission_id = str(uuid.uuid4())
        self.active_missions[mission_id] = {
            "target": target,
            "status": "running",
            "start_time": datetime.now().isoformat()
        }
        return mission_id

    async def stop_mission(self, mission_id: str):
        if mission_id in self.active_missions:
            self.active_missions[mission_id]["status"] = "stopped"
            return True
        return False

    async def stream_mission(self, mission_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        """Generates simulated telemetry for the dashboard"""
        target = self.active_missions.get(mission_id, {}).get("target", "Unknown")
        
        # Initial log
        yield {
            "type": "log", 
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": "INFO", 
            "message": f"Mission initialized against target: {target}"
        }
        yield {"type": "progress", "phase": "Initializing", "percent": 5}
        await asyncio.sleep(1)

        # Phase 1: Recon
        yield {
            "type": "log",
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": "INFO",
            "message": "Starting Port Scan (Nmap -sS -T4)..."
        }
        yield {"type": "progress", "phase": "Port Scanning", "percent": 20}
        await asyncio.sleep(1.5)
        
        yield {
            "type": "log",
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": "SUCCESS",
            "message": "Port 80/tcp OPEN (http-server)"
        }
        yield {
            "type": "log",
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": "SUCCESS",
            "message": "Port 443/tcp OPEN (ssl/https)"
        }
        
        # Phase 2: Vuln Scan
        yield {"type": "progress", "phase": "Vulnerability Scan", "percent": 45}
        await asyncio.sleep(1)
        
        yield {
            "type": "log",
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": "WARNING",
            "message": "Potential SQL Injection detected in /api/login"
        }
        
        # Send a finding to the UI
        yield {
            "type": "finding",
            "data": {
                "title": "SQL Injection (Blind)",
                "severity": "Critical",
                "cvss": 9.8,
                "location": "/api/login"
            }
        }
        
        yield {"type": "progress", "phase": "Exploitation", "percent": 70}
        await asyncio.sleep(1.5)
        
        yield {
            "type": "log",
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": "ERROR",
            "message": "Exploit attempt CVE-2023-XXXX launched..."
        }
        
        yield {"type": "progress", "phase": "Finalizing", "percent": 90}
        await asyncio.sleep(1)
        
        yield {
            "type": "log",
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": "INFO",
            "message": "Mission completed. Report generated."
        }
        yield {"type": "progress", "phase": "Complete", "percent": 100}
        yield {"type": "status", "status": "completed"}

manager = MockMissionManager()

# --- ENDPOINTS ---

@app.get("/", response_class=HTMLResponse)
async def read_root():
    """Serve the Dashboard"""
    dashboard_path = TEMPLATE_DIR / "dashboard.html"
    if not dashboard_path.exists():
        return HTMLResponse("<h1>Error: dashboard.html not found in templates directory</h1>", status_code=404)
    return HTMLResponse(dashboard_path.read_text(encoding="utf-8"))

@app.post("/missions/")
async def create_mission(request: MissionRequest):
    """Start a mission"""
    mission_id = await manager.start_mission(request.target)
    return {"mission_id": mission_id}

@app.post("/missions/{mission_id}/stop")
async def stop_mission(mission_id: str):
    """Stop a mission"""
    await manager.stop_mission(mission_id)
    return {"status": "stopped"}

@app.websocket("/ws/missions/{mission_id}")
async def mission_websocket(websocket: WebSocket, mission_id: str):
    """WebSocket for live mission telemetry"""
    await websocket.accept()
    try:
        async for data in manager.stream_mission(mission_id):
            await websocket.send_json(data)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        try:
            await websocket.close()
        except:
            pass

@app.post("/ai/chat")
async def ai_chat(request: ChatRequest):
    """Simulated AI Chat response"""
    # Simple keyword matching to make it feel responsive
    prompt = request.prompt.lower()
    response = "I am analyzing the target data. Please specify your request."
    
    if "sql" in prompt:
        response = "The SQL Injection found in /api/login is a Boolean-based Blind injection. It allows an attacker to infer database content by asking true/false questions. \n\n**Remediation:** Use parameterized queries (Prepared Statements) instead of string concatenation."
    elif "risk" in prompt:
        response = "The overall risk score is **Critical (9.8)** due to the presence of an unauthenticated RCE vulnerability and multiple SQL injection points."
    elif "exploit" in prompt:
        response = "I can attempt to exploit the SQLi to dump the users table. However, this requires authorization. Shall I proceed with the `sqlmap` module?"
    
    await asyncio.sleep(0.5) # Simulate thinking
    return {"response": response}

@app.post("/settings")
async def update_settings(settings: Dict[str, Any] = Body(...)):
    """Handle settings updates (e.g. ShadowHawk mode)"""
    logger.info(f"Settings updated: {settings}")
    return {"status": "updated"}

@app.get("/health")
async def health():
    return {"status": "healthy"}
