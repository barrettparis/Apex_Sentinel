import asyncio
import uuid
import logging
import shutil
from typing import Dict, Any, AsyncGenerator
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles  # <--- Added import
from pydantic import BaseModel, field_validator

from apex_sentinel.core.orchestrator import Orchestrator
from apex_sentinel.utils.telemetry import setup_telemetry
from apex_sentinel.core.config import settings
from apex_sentinel.core.dream_engine import AdversarialDreamEngine

# Setup logging
logger = logging.getLogger("api")

# Initialize telemetry on startup
setup_telemetry("apex-api")

# --- LIFESPAN MANAGER ---
dream_engine = AdversarialDreamEngine()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await dream_engine.start_dreaming()
    yield
    # Shutdown
    await dream_engine.stop_dreaming()
# ------------------------

app = FastAPI(title="Apex Sentinel API", lifespan=lifespan)

# --- STATIC & TEMPLATE SETUP ---
# Ensure directories exist
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
template_dir = Path(__file__).parent / "templates"
template_dir.mkdir(exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=static_dir), name="static")
# -------------------------------

# In-memory mission store
mission_store: Dict[str, Any] = {}

class MissionRequest(BaseModel):
    target: str
    mode: str = "docker"

    @field_validator('mode')
    @classmethod
    def validate_mode(cls, v: str) -> str:
        valid_modes = ["docker", "local", "mirage", "external", "live", "none"]
        if v not in valid_modes:
            raise ValueError(f"Invalid mode: {v}. Must be one of {valid_modes}")
        return v

class MissionManager:
    """Manages async execution of missions"""
    
    async def start_mission(self, target: str, mode: str) -> str:
        mission_id = str(uuid.uuid4())
        mission_store[mission_id] = {
            "id": mission_id,
            "target": target,
            "mode": mode,
            "status": "starting",
            "result": None
        }
        
        # Run in background
        asyncio.create_task(self._run_mission_task(mission_id, target, mode))
        return mission_id

    async def _run_mission_task(self, mission_id: str, target: str, mode: str):
        mission_store[mission_id]["status"] = "running"
        try:
            # Instantiate a new orchestrator for this mission
            orch = Orchestrator(sandbox_mode=mode)
            result = await orch.run_mission(target)
            
            mission_store[mission_id]["status"] = "completed"
            mission_store[mission_id]["result"] = result
        except Exception as e:
            mission_store[mission_id]["status"] = "failed"
            mission_store[mission_id]["error"] = str(e)

    def get_mission_status(self, mission_id: str) -> Dict[str, Any]:
        if mission_id not in mission_store:
            raise HTTPException(status_code=404, detail="Mission not found")
        return mission_store[mission_id]

    async def stream_mission(self, mission_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        if mission_id not in mission_store:
            yield {"error": "Mission not found"}
            return

        last_status = None
        
        while True:
            current_data = mission_store.get(mission_id)
            if not current_data:
                break
                
            current_status = current_data["status"]
            
            # Poll for status change
            if current_status != last_status:
                yield {
                    "mission_id": mission_id,
                    "status": current_status,
                    "result": current_data.get("result") if current_status == "completed" else None
                }
                last_status = current_status
            
            if current_status in ["completed", "failed"]:
                break
                
            await asyncio.sleep(1)

manager = MissionManager()

@app.get("/", response_class=HTMLResponse)
async def read_root():
    """Serve the Apex Sentinel Dashboard"""
    dashboard_path = template_dir / "dashboard.html"
    if dashboard_path.exists():
        return dashboard_path.read_text(encoding="utf-8")
    return "<h1>Dashboard template not found</h1>"

@app.post("/missions/")
async def create_mission(request: MissionRequest):
    """Start a new penetration test mission"""
    mission_id = await manager.start_mission(request.target, request.mode)
    return {"mission_id": mission_id}

@app.get("/missions/{mission_id}")
async def get_mission_status(mission_id: str):
    """Get status of running mission"""
    return manager.get_mission_status(mission_id)

@app.websocket("/ws/missions/{mission_id}")
async def mission_stream(websocket: WebSocket, mission_id: str):
    """Real-time mission updates"""
    await websocket.accept()
    try:
        async for update in manager.stream_mission(mission_id):
            await websocket.send_json(update)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        await websocket.close()

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "0.1.0",
        "services": {
            "docker": "connected" if shutil.which("docker") else "unavailable",
            "nmap": "available" if shutil.which("nmap") else "missing",
            "nuclei": "available" if shutil.which("nuclei") else "missing"
        }
    }
