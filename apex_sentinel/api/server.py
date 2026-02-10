import asyncio
import json
import logging
import uuid
import random
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, AsyncGenerator

import aiohttp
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

# --- SETTINGS & AI SERVICE ---
SYSTEM_SETTINGS = {
    "ai_provider": "openrouter",
    "api_key": "",
    "model_name": "openai/gpt-3.5-turbo"
}

class AIChatService:
    async def get_response(self, prompt: str) -> str:
        provider = SYSTEM_SETTINGS.get("ai_provider")
        api_key = SYSTEM_SETTINGS.get("api_key")
        model = SYSTEM_SETTINGS.get("model_name")

        if not api_key:
            return "⚠️ Error: API Key not configured. Please click the Settings icon (top right) to configure your AI provider."

        # Default to OpenRouter/OpenAI compatible endpoint
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "Apex Sentinel"
        }

        if provider == "openai":
            url = "https://api.openai.com/v1/chat/completions"
            # Remove OpenRouter specific headers for OpenAI
            if "HTTP-Referer" in headers: del headers["HTTP-Referer"]
            if "X-Title" in headers: del headers["X-Title"]

        payload = {
            "model": model or "openai/gpt-3.5-turbo",
            "messages": [
                {"role": "system", "content": "You are Apex Sentinel, an advanced offensive security AI assistant. Provide concise, technical, and actionable security advice."},
                {"role": "user", "content": prompt}
            ]
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=headers) as resp:
                    if resp.status != 200:
                        err_text = await resp.text()
                        logger.error(f"AI API Error: {resp.status} - {err_text}")
                        return f"Error from AI Provider ({resp.status}): {err_text}"
                    
                    data = await resp.json()
                    if "choices" in data and len(data["choices"]) > 0:
                        return data["choices"][0]["message"]["content"]
                    else:
                        return "Error: No response content received from AI provider."
        except Exception as e:
            logger.error(f"AI Connection Error: {e}")
            return f"Connection Error: {str(e)}"

ai_service = AIChatService()

# --- MISSION MANAGER ---
class MissionManager:
    def __init__(self):
        self.active_missions = {}

    async def start_mission(self, target: str):
        mission_id = str(uuid.uuid4())
        self.active_missions[mission_id] = {
            "target": target,
            "status": "running",
            "start_time": datetime.now().isoformat()
        }
        logger.info(f"Mission started: {mission_id} against {target}")
        return mission_id

    async def stop_mission(self, mission_id: str):
        if mission_id in self.active_missions:
            self.active_missions[mission_id]["status"] = "stopped"
            logger.info(f"Mission stopped: {mission_id}")
            return True
        return False

    async def stream_mission(self, mission_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Streams mission events.
        Now stripped of mock data generation. It waits for real events (not yet implemented).
        """
        target = self.active_missions.get(mission_id, {}).get("target", "Unknown")
        
        # Initial connection log
        yield {
            "type": "log", 
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": "INFO", 
            "message": f"Mission initialized against target: {target}"
        }
        yield {"type": "progress", "phase": "Ready", "percent": 0}

        # Keep connection alive until stopped
        while self.active_missions.get(mission_id, {}).get("status") == "running":
            # In the future, this will pop events from a queue (Redis/ZMQ)
            await asyncio.sleep(1)
        
        yield {
            "type": "log",
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": "INFO", 
            "message": "Mission stopped."
        }

manager = MissionManager()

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
    """Real AI Chat response"""
    response = await ai_service.get_response(request.prompt)
    return {"response": response}

@app.post("/settings")
async def update_settings(settings: Dict[str, Any] = Body(...)):
    """Handle settings updates"""
    # Update global settings
    if "ai_provider" in settings: SYSTEM_SETTINGS["ai_provider"] = settings["ai_provider"]
    if "api_key" in settings: SYSTEM_SETTINGS["api_key"] = settings["api_key"]
    if "model_name" in settings: SYSTEM_SETTINGS["model_name"] = settings["model_name"]
    
    logger.info("Settings updated successfully")
    return {"status": "updated"}

@app.get("/health")
async def health():
    return {"status": "healthy"}
