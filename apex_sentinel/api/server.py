from apex_sentinel.api.routes import gaming_pentest
import asyncio
import json
import logging
import uuid
import random
import re
import csv
import io
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, AsyncGenerator, List, Optional

try:
    import psutil  # type: ignore
except ModuleNotFoundError:
    psutil = None

try:
    import aiohttp  # type: ignore
except ModuleNotFoundError:
    aiohttp = None
from fastapi import FastAPI, WebSocket, HTTPException, Body, Depends
from fastapi.responses import HTMLResponse, StreamingResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel

from apex_sentinel.tools.shell import ShellTool
from apex_sentinel.tools.installer import ToolInstaller
from apex_sentinel.tools.registry import registry
from apex_sentinel.tools.executor import ToolExecutor
from apex_sentinel.core.orchestrator import PentestOrchestrator
from apex_sentinel.core.config import settings
from apex_sentinel.ai.llm_client import llm_client # Import global LLM client

# Optional Manual UI (Gradio)
try:
    import gradio as gr  # type: ignore
except ModuleNotFoundError:
    gr = None

# Optional Imports
try:
    from sqlalchemy.orm import Session
    from passlib.context import CryptContext
    from jose import JWTError, jwt
    from apex_sentinel.db import (
        init_db, get_db, SessionLocal,
        Target as DBTarget, Scan as DBScan, User as DBUser, Finding as DBFinding,
        DBMissionPhaseState, DBExecutionEvent
    )
    AUTH_AVAILABLE = True
except ImportError as e:
    logging.warning(f"Missing dependencies for Auth/DB: {e}. Running in limited mode.")
    AUTH_AVAILABLE = False
    Session = Any
    init_db = lambda: None
    get_db = lambda: None
    SessionLocal = lambda: None
    DBTarget = DBScan = DBUser = DBFinding = DBMissionPhaseState = DBExecutionEvent = None

# Force disable Auth
AUTH_AVAILABLE = False

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api")

# SECURITY CONFIG
SECRET_KEY = "your-secret-key-keep-it-secret"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

if AUTH_AVAILABLE:
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)
else:
    oauth2_scheme = lambda: "dummy_token"

app = FastAPI(title="Apex Sentinel API")

app.include_router(gaming_pentest.router)

if gr is not None:
    try:
        from manual_ui.gradio_app import build_demo

        app = gr.mount_gradio_app(app, build_demo(), path="/manual")
        logger.info("Mounted Manual Tester UI at /manual")
    except Exception as e:
        logger.warning(f"Failed to mount Manual Tester UI: {e}")

@app.on_event("startup")
async def on_startup():
    init_db()
    load_settings()
    # llm_client initialization happens at module load using static settings.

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
SETTINGS_FILE = BASE_DIR / "settings.json"
RESULTS_DIR = Path("results") # Default if not in settings

TEMPLATE_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# --- AUTH UTILS ---
def verify_password(plain_password, hashed_password):
    if not AUTH_AVAILABLE: return True
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    if not AUTH_AVAILABLE: return "hashed"
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: timedelta = None):
    if not AUTH_AVAILABLE: return "dummy_token"
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    if not AUTH_AVAILABLE:
        class DummyUser:
            id = 1
            username = "admin"
        return DummyUser()

    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
        
    user = db.query(DBUser).filter(DBUser.username == username).first()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user

# --- MODELS ---
class MissionRequest(BaseModel):
    target: str
    description: str = "Perform a comprehensive security assessment."
    selected_tools: List[str] = []
    mode: str = "docker"
    tool_params: Dict[str, Any] = {}

class CommandRequest(BaseModel):
    command: str

class ChatRequest(BaseModel):
    prompt: str

class UserCreate(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class StatsResponse(BaseModel):
    total_vulnerabilities: int
    critical_risks: int
    total_scans: int
    unique_targets: int

class ReportResponse(BaseModel):
    id: str
    timestamp: str
    target: str
    vuln_count: int
    critical_count: int
    risk_score: int
    status: str
    port_count: int

# --- SETTINGS & AI SERVICE ---
def load_settings():
    defaults = {
        "ai_provider": "openrouter",
        "api_key": "",
        "model_name": "openai/gpt-3.5-turbo",
        "unrestricted_mode": False
    }
    if SETTINGS_FILE.exists():
        try:
            text = SETTINGS_FILE.read_text()
            if text.strip():
                defaults.update(json.loads(text))
        except Exception as e:
            logger.error(f"Error loading settings: {e}")
    return defaults

def save_settings_file():
    try:
        SETTINGS_FILE.write_text(json.dumps(SYSTEM_SETTINGS, indent=2))
    except Exception as e:
        logger.error(f"Error saving settings: {e}")

SYSTEM_SETTINGS = load_settings()

# --- NOTIFICATION MANAGER ---
class NotificationManager:
    def __init__(self):
        self.notifications = []
        self._lock = asyncio.Lock()

    def get_all(self) -> List[Dict]:
        return self.notifications

    async def add(self, title: str, message: str, type: str = "info"):
        async with self._lock:
            self.notifications.insert(0, {
                "id": len(self.notifications) + 1,
                "title": title,
                "message": message,
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "read": False,
                "type": type
            })
            # Keep only last 100
            if len(self.notifications) > 100:
                self.notifications.pop()

    def mark_all_read(self):
        for n in self.notifications:
            n["read"] = True

notification_manager = NotificationManager()

class AIChatService:
    async def get_response(self, prompt: str, history: List[Dict] = None) -> str:
        if aiohttp is None:
            return "Error: aiohttp is not installed on the server (AI chat disabled)."

        provider = SYSTEM_SETTINGS.get("ai_provider")
        api_key = SYSTEM_SETTINGS.get("api_key")
        model = SYSTEM_SETTINGS.get("model_name")
        
        if not api_key and provider != "ollama":
            return "⚠️ Error: API Key not configured."

        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "Apex Sentinel"
        }

        if provider == "openai":
            url = "https://api.openai.com/v1/chat/completions"
            if "HTTP-Referer" in headers: del headers["HTTP-Referer"]
            if "X-Title" in headers: del headers["X-Title"]
        elif provider == "ollama":
            url = "http://localhost:11434/v1/chat/completions"
            headers = {"Content-Type": "application/json"}

        messages = history if history else [{"role": "user", "content": prompt}]

        async with aiohttp.ClientSession() as session:
            payload = {"model": model or "openai/gpt-3.5-turbo", "messages": messages}
            try:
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
        self.mission_history = []
        self._load_history()

    def _load_history(self):
        """Load past mission artifacts from disk."""
        try:
            if not RESULTS_DIR.exists(): return
            
            count = 0
            for target_dir in RESULTS_DIR.iterdir():
                if not target_dir.is_dir(): continue
                
                for mission_dir in target_dir.iterdir():
                    report_file = mission_dir / "report.json"
                    if report_file.exists():
                        try:
                            with open(report_file, 'r') as f:
                                data = json.load(f)
                                # Ensure status is not running if loaded from disk
                                if data.get("status") == "running":
                                    data["status"] = "stopped"
                                self.mission_history.append(data)
                                count += 1
                        except Exception as e:
                            logger.error(f"Failed to load report {report_file}: {e}")
            
            # Sort by start time desc
            self.mission_history.sort(key=lambda x: x.get("start_time", ""), reverse=True)
            logger.info(f"Loaded {count} past missions from history.")
        except Exception as e:
            logger.error(f"Error loading history: {e}")

    async def start_mission(self, target: str, description: str, selected_tools: List[str], mode: str = "standard", tool_params: Dict[str, Any] = None):
        mission_id = str(uuid.uuid4())
        start_time = datetime.now().isoformat()
        
        # Initialize mission data structure with custom plan
        self.active_missions[mission_id] = {
            "id": mission_id,
            "target": target,
            "description": description,
            "mode": mode,
            "selected_tools": selected_tools,
            "tool_params": tool_params or {},
            "status": "running",
            "start_time": start_time,
            "shell": ShellTool(), # Stateful shell
            "findings": [],
            "phases": [], # Store full raw data here
            "logs": [
                {
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "level": "INFO",
                    "message": f"Mission initialized: {mode} - {target}"
                }
            ]
        }
        
        logger.info(f"Mission started: {mission_id} ({mode})")
        await notification_manager.add("Mission Started", f"Scan initiated against {target}", "info")
        return mission_id

    async def stop_mission(self, mission_id: str):
        if mission_id in self.active_missions:
            self.active_missions[mission_id]["status"] = "stopped"
            mission_data = self.active_missions[mission_id]
            mission_data["end_time"] = datetime.now().isoformat()
            
            # Save artifacts to disk
            await self.save_mission_artifacts(mission_data)
            
            if "shell" in mission_data:
                del mission_data["shell"]
                
            self.mission_history.append(mission_data)
            del self.active_missions[mission_id]
            
            logger.info(f"Mission stopped and archived: {mission_id}")
            await notification_manager.add("Mission Stopped", f"Scan stopped for {mission_data['target']}", "warning")
            return True
        return False

    async def save_mission_artifacts(self, mission_data: Dict):
        """Save mission data to structured files"""
        try:
            target_safe = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', mission_data['target'])
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            mission_dir = RESULTS_DIR / target_safe / f"{timestamp}_{mission_data['id'][:8]}"
            mission_dir.mkdir(parents=True, exist_ok=True)

            # Save JSON Data
            with open(mission_dir / "report.json", "w") as f:
                json.dump(mission_data, f, indent=2, default=str)

            # Save Logs
            with open(mission_dir / "mission.log", "w") as f:
                for log in mission_data.get("logs", []):
                    f.write(f"[{log['time']}] [{log['level']}] {log['message']}\n")

            # Generate and Save HTML Report
            html_content = generate_html_report(mission_data)
            with open(mission_dir / "report.html", "w") as f:
                f.write(html_content)
                
            logger.info(f"Saved mission artifacts to {mission_dir}")
            
        except Exception as e:
            logger.error(f"Failed to save mission artifacts: {e}")

    async def stream_mission(self, mission_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        mission_data = self.active_missions.get(mission_id)
        if not mission_data:
            return

        # Send existing logs
        for log in mission_data["logs"]:
            yield {"type": "log", **log}

        if mission_data.get("mode") == "installation":
            try:
                installer = ToolInstaller(mission_data["shell"], llm_client)
                url = mission_data["target"]
                
                async for event in installer.install_from_github(url):
                    if event["type"] == "log":
                        if "time" not in event:
                            event["time"] = datetime.now().strftime("%H:%M:%S")
                        mission_data["logs"].append(event)
                    yield event
                    
            except Exception as e:
                logger.error(f"Installation crashed: {e}")
                log_entry = {"time": datetime.now().strftime("%H:%M:%S"), "level": "ERROR", "message": f"CRITICAL ERROR: {str(e)}"}
                mission_data["logs"].append(log_entry)
                yield {"type": "log", **log_entry}
                yield {"type": "status", "status": "failed", "result": "error"}
            
            await self.stop_mission(mission_id)
            return

        if mission_data.get("mode") == "Tool Execution":
            # Execute the single tool if params are present
            if mission_data.get("tool_params"):
                tool_name = mission_data["selected_tools"][0]
                params = mission_data.get("tool_params", {})
                
                # Use ToolExecutor for dynamic execution
                executor = ToolExecutor(registry)
                
                mission_data["logs"].append({"time": datetime.now().strftime("%H:%M:%S"), "level": "INFO", "message": f"Executing tool: {tool_name}"})
                yield {"type": "log", "time": datetime.now().strftime("%H:%M:%S"), "level": "INFO", "message": f"Executing tool: {tool_name}"}
                
                result = await executor.execute_dynamic_tool(tool_name, params)
                
                if "error" in result and "stdout" not in result:
                     output = f"Error: {result['error']}"
                else:
                     output = result.get("stdout", "") + result.get("stderr", "")
                
                mission_data["logs"].append({"time": datetime.now().strftime("%H:%M:%S"), "level": "TERM", "message": output})
                yield {"type": "log", "time": datetime.now().strftime("%H:%M:%S"), "level": "TERM", "message": output}
                
                mission_data["status"] = "completed"
                yield {"type": "status", "status": "completed"}
                await self.stop_mission(mission_id)
                return

            # Just keep the stream open and poll for new logs from manual commands
            last_log_index = len(mission_data["logs"])
            
            while mission_data["status"] == "running":
                current_len = len(mission_data["logs"])
                if current_len > last_log_index:
                    for i in range(last_log_index, current_len):
                        yield {"type": "log", **mission_data["logs"][i]}
                    last_log_index = current_len
                
                await asyncio.sleep(0.2)
            
            # Send any final logs
            if len(mission_data["logs"]) > last_log_index:
                for i in range(last_log_index, len(mission_data["logs"])):
                    yield {"type": "log", **mission_data["logs"][i]}
            
            yield {"type": "status", "status": "completed"}
            return

        target = mission_data["target"]
        # Initialize Orchestrator with custom plan
        description = mission_data.get("description", "")
        orchestrator = PentestOrchestrator(target, custom_plan=description)
        
        # Stream events
        async for event in orchestrator.execute_full_pentest():
            if mission_data["status"] != "running":
                break
                
            if event["type"] == "log":
                if "time" not in event:
                    event["time"] = datetime.now().strftime("%H:%M:%S")
                mission_data["logs"].append(event)
                
                # DB Event Tracking
                if AUTH_AVAILABLE:
                    try:
                        db = SessionLocal()
                        scan = db.query(DBScan).filter(DBScan.uuid == mission_id).first()
                        if scan:
                            db_event = DBExecutionEvent(
                                scan_id=scan.id,
                                phase=event.get("phase", "unknown"),
                                event_type="log",
                                data={"message": event.get("message"), "level": event.get("level")}
                            )
                            db.add(db_event)
                            db.commit()
                        db.close()
                    except Exception: pass
                
            elif event["type"] == "finding":
                finding_json = event["data"]
                if "timestamp" not in finding_json:
                    finding_json["timestamp"] = datetime.now().isoformat()
                mission_data["findings"].append(finding_json)
                
                if AUTH_AVAILABLE:
                    try:
                        db = SessionLocal()
                        scan = db.query(DBScan).filter(DBScan.uuid == mission_id).first()
                        if scan:
                            db_finding = DBFinding(
                                scan_id=scan.id,
                                title=finding_json.get("title", "Unknown"),
                                severity=finding_json.get("severity", "low"),
                                description=finding_json.get("description", ""),
                                location=finding_json.get("location", "")
                            )
                            db.add(db_finding)
                            db.commit()
                        db.close()
                    except Exception as e:
                        logger.error(f"DB Error: {e}")

            elif event["type"] == "phase_data":
                mission_data["phases"].append(event["data"])
                
                # DB Phase Tracking
                if AUTH_AVAILABLE:
                    try:
                        db = SessionLocal()
                        scan = db.query(DBScan).filter(DBScan.uuid == mission_id).first()
                        if scan:
                            db_phase = DBMissionPhaseState(
                                scan_id=scan.id,
                                phase=event.get("phase"),
                                progress=100.0, # Phase complete
                                results=event.get("data")
                            )
                            db.add(db_phase)
                            db.commit()
                        db.close()
                    except Exception: pass

            yield event
            await asyncio.sleep(0.1)

        log_msg = "Mission finished."
        mission_data["logs"].append({"time": datetime.now().strftime("%H:%M:%S"), "level": "INFO", "message": log_msg})
        yield {"type": "log", "time": datetime.now().strftime("%H:%M:%S"), "level": "INFO", "message": log_msg}
        yield {"type": "status", "status": "completed"}
        
        await self.stop_mission(mission_id)

manager = MissionManager()

def generate_html_report(mission: Dict) -> str:
    target = mission.get('target', 'Unknown')
    date = mission.get('start_time', datetime.now().isoformat())
    findings = mission.get("findings", [])
    phases = mission.get("phases", [])
    
    # Stats & Score
    sev_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
    for f in findings:
        s = f.get('severity', 'info').lower()
        if s in sev_counts: sev_counts[s] += 1
    
    risk_score = 100 - (sev_counts["critical"] * 25 + sev_counts["high"] * 15 + sev_counts["medium"] * 5 + sev_counts["low"])
    risk_score = max(0, risk_score)
    
    risk_grade = "A" if risk_score >= 90 else "B" if risk_score >= 80 else "C" if risk_score >= 70 else "D" if risk_score >= 60 else "F"
    grade_color = "#22c55e" if risk_grade == "A" else "#3b82f6" if risk_grade == "B" else "#eab308" if risk_grade == "C" else "#f97316" if risk_grade == "D" else "#ef4444"

    # Findings HTML
    findings_html = ""
    for f in findings:
        sev = f.get('severity', 'low').lower()
        color = "#ef4444" if sev == "critical" else "#f97316" if sev == "high" else "#eab308" if sev == "medium" else "#3b82f6"
        
        findings_html += f"""
        <div class="finding-card" style="border-left: 4px solid {color}">
            <div class="finding-header">
                <h3 class="finding-title">{f.get('title')}</h3>
                <span class="severity-badge" style="background-color: {color}">{sev.upper()}</span>
            </div>
            <div class="finding-meta">
                <span><strong>Location:</strong> {f.get('location')}</span>
                <span><strong>Tool:</strong> {f.get('tool', 'Unknown')}</span>
            </div>
            <p class="finding-desc">{f.get('description')}</p>
            {f'<div class="remediation"><strong>Remediation:</strong> {f.get("remediation")}</div>' if f.get("remediation") else ''}
        </div>
        """

    # Network HTML
    network_html = ""
    recon_phase = next((p for p in phases if p.get('phase') == 'reconnaissance'), None)
    if recon_phase and 'results' in recon_phase:
        nmap_res = next((r for r in recon_phase['results'] if r.get('type') == 'nmap'), None)
        if nmap_res and 'ports' in nmap_res:
            rows = ""
            for p in nmap_res['ports']:
                rows += f"<tr><td>{p['port']}</td><td>{p.get('protocol', 'tcp')}</td><td>{p['service']}</td><td><span class='status-open'>Open</span></td></tr>"
            network_html = f"""
            <div class="section-card">
                <h2>Open Ports</h2>
                <table class="data-table">
                    <thead><tr><th>Port</th><th>Protocol</th><th>Service</th><th>State</th></tr></thead>
                    <tbody>{rows}</tbody>
                </table>
            </div>
            """

    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Security Assessment - {target}</title>
        <style>
            :root {{ --primary: #2563eb; --bg: #f8fafc; --card: #ffffff; --text: #1e293b; --border: #e2e8f0; }}
            body {{ font-family: system-ui, -apple-system, sans-serif; line-height: 1.6; color: var(--text); background: var(--bg); margin: 0; padding: 40px; }}
            .container {{ max-width: 1000px; margin: 0 auto; }}
            
            .header {{ background: var(--card); padding: 30px; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); margin-bottom: 30px; display: flex; justify-content: space-between; align-items: center; }}
            .header-info h1 {{ margin: 0 0 10px 0; font-size: 24px; }}
            .header-meta {{ color: #64748b; font-size: 14px; }}
            
            .score-box {{ text-align: center; padding: 15px 30px; background: {grade_color}15; border-radius: 8px; border: 2px solid {grade_color}; }}
            .score-grade {{ display: block; font-size: 42px; font-weight: 800; color: {grade_color}; line-height: 1; }}
            .score-label {{ font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 1px; color: {grade_color}; }}
            
            .stats-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin-bottom: 30px; }}
            .stat-card {{ background: var(--card); padding: 20px; border-radius: 8px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
            .stat-val {{ display: block; font-size: 28px; font-weight: 700; margin-bottom: 5px; }}
            .stat-label {{ font-size: 13px; color: #64748b; text-transform: uppercase; }}
            
            .section-title {{ font-size: 18px; font-weight: 700; margin: 40px 0 20px 0; padding-bottom: 10px; border-bottom: 2px solid var(--border); }}
            
            .finding-card {{ background: var(--card); padding: 20px; margin-bottom: 20px; border-radius: 6px; box-shadow: 0 1px 2px rgba(0,0,0,0.05); }}
            .finding-header {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 15px; }}
            .finding-title {{ margin: 0; font-size: 18px; }}
            .severity-badge {{ color: white; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 700; }}
            .finding-meta {{ font-size: 13px; color: #64748b; margin-bottom: 15px; font-family: monospace; }}
            .finding-meta span {{ margin-right: 20px; }}
            .remediation {{ margin-top: 15px; padding: 15px; background: #f1f5f9; border-radius: 6px; font-size: 14px; }}
            
            .data-table {{ width: 100%; border-collapse: collapse; background: var(--card); border-radius: 8px; overflow: hidden; }}
            .data-table th {{ background: #f1f5f9; text-align: left; padding: 12px 20px; font-size: 13px; font-weight: 600; text-transform: uppercase; }}
            .data-table td {{ padding: 12px 20px; border-bottom: 1px solid var(--border); font-size: 14px; }}
            .status-open {{ color: #16a34a; font-weight: 600; background: #dcfce7; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
            
            @media print {{ body {{ padding: 0; background: white; }} .container {{ max-width: 100%; }} }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <div class="header-info">
                    <h1>Security Assessment Report</h1>
                    <div class="header-meta">
                        Target: <strong>{target}</strong><br>
                        Scan ID: {mission['id']}<br>
                        Date: {date}
                    </div>
                </div>
                <div class="score-box">
                    <span class="score-grade">{risk_grade}</span>
                    <span class="score-label">Security Score</span>
                </div>
            </div>

            <div class="stats-grid">
                <div class="stat-card">
                    <span class="stat-val" style="color: #ef4444">{sev_counts['critical']}</span>
                    <span class="stat-label">Critical</span>
                </div>
                <div class="stat-card">
                    <span class="stat-val" style="color: #f97316">{sev_counts['high']}</span>
                    <span class="stat-label">High</span>
                </div>
                <div class="stat-card">
                    <span class="stat-val" style="color: #eab308">{sev_counts['medium']}</span>
                    <span class="stat-label">Medium</span>
                </div>
                <div class="stat-card">
                    <span class="stat-val" style="color: #3b82f6">{len(findings)}</span>
                    <span class="stat-label">Total Issues</span>
                </div>
            </div>

            <h2 class="section-title">Executive Summary</h2>
            <p>Apex Sentinel performed an automated security assessment against <strong>{target}</strong>. The scan identified <strong>{len(findings)}</strong> potential issues, with a security score of <strong>{risk_score}/100</strong>.</p>
            
            {network_html}

            <h2 class="section-title">Detailed Findings</h2>
            {findings_html if findings_html else '<div class="finding-card" style="text-align:center; color:#64748b">No vulnerabilities detected.</div>'}
            
            <div style="margin-top: 50px; text-align: center; color: #94a3b8; font-size: 12px;">
                Generated by Apex Sentinel Autonomous Security System
            </div>
        </div>
    </body>
    </html>
    """

# --- ENDPOINTS ---

@app.post("/register", response_model=Token)
async def register(user: UserCreate, db: Session = Depends(get_db)):
    if not AUTH_AVAILABLE:
        return {"access_token": "dummy_token", "token_type": "bearer"}
    
    db_user = db.query(DBUser).filter(DBUser.username == user.username).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    hashed_password = get_password_hash(user.password)
    new_user = DBUser(username=user.username, hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    access_token = create_access_token(data={"sub": new_user.username})
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # Always allow login
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": form_data.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/api/filesystem/list")
async def list_filesystem(path: str = None):
    """List files and directories for the file browser."""
    if not path:
        # Default to wordlists dir or home
        target_path = settings.data_dir / "wordlists"
        if not target_path.exists():
            target_path = Path.home()
    else:
        target_path = Path(path)

    try:
        target_path = target_path.resolve()
        if not target_path.exists():
             # Fallback to root if path invalid
             target_path = Path("/")
    except Exception:
        target_path = Path("/")

    items = []
    try:
        # Add parent directory entry
        if target_path.parent != target_path:
             items.append({"name": "..", "type": "dir", "path": str(target_path.parent)})

        for item in target_path.iterdir():
            try:
                stat = item.stat()
                items.append({
                    "name": item.name,
                    "type": "dir" if item.is_dir() else "file",
                    "path": str(item),
                    "size": stat.st_size
                })
            except Exception:
                continue # Skip unreadable items
    except PermissionError:
        pass # Return empty if permission denied on dir

    # Sort directories first
    items.sort(key=lambda x: (x["type"] != "dir", x["name"].lower()))

    return {
        "current_path": str(target_path),
        "items": items
    }

@app.post("/api/tools/add")
async def add_tool(card: Dict[str, Any] = Body(...)):
    """Add a new tool via JSON card definition."""
    if registry.save_tool_card(card):
        return {"status": "success", "message": f"Tool {card.get('name')} added."}
    raise HTTPException(status_code=500, detail="Failed to save tool card.")

@app.get("/api/tools/cards")
async def get_tool_cards():
    """Get all tool cards for UI display."""
    cards = []
    for path in registry.cards_dir.glob("*.json"):
        try:
            with open(path, 'r') as f:
                cards.append(json.load(f))
        except: pass
    return cards

@app.get("/api/tools/catalog")
async def get_tool_catalog():
    """Returns all registered tools grouped by category for the sidebar."""
    catalog = {}
    for name in registry.list_tools():
        tool = registry.get(name)
        if not tool: continue
        cat = getattr(tool, 'category', 'Misc')
        if cat not in catalog:
            catalog[cat] = []
        catalog[cat].append({
            "name": name,
            "description": tool.__doc__.strip() if tool.__doc__ else f"Execute {name}"
        })
    return catalog

@app.get("/api/tools/{name}/schema")
async def get_tool_schema(name: str):
    """Returns the JSON schema for dynamic form generation."""
    tool = registry.get(name)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    return tool.config_model.model_json_schema()

@app.get("/api/dashboard/summary")
async def get_dashboard_summary(db: Session = Depends(get_db)):
    """Aggregated dashboard stats matching UI expectations."""
    # Calculate stats
    total_vulns = 0
    critical_risks = 0
    all_missions = list(manager.active_missions.values()) + manager.mission_history
    
    for m in all_missions:
        for f in m.get("findings", []):
            total_vulns += 1
            if f.get("severity", "").lower() in ["critical", "high"]:
                critical_risks += 1
                
    unique_targets = len(set(m["target"] for m in all_missions))
    
    # AI Status
    ai_config = {
        "provider": SYSTEM_SETTINGS.get("ai_provider"),
        "configured": bool(SYSTEM_SETTINGS.get("api_key") or SYSTEM_SETTINGS.get("ai_provider") == "ollama"),
        "ollama_reachable": None
    }
    
    # Check Ollama if selected
    if ai_config["provider"] == "ollama":
        try:
            async with aiohttp.ClientSession() as session:
                base = SYSTEM_SETTINGS.get("ollama_base_url", "http://localhost:11434")
                async with session.get(f"{base}/api/tags", timeout=1) as resp:
                    ai_config["ollama_reachable"] = (resp.status == 200)
        except:
            ai_config["ollama_reachable"] = False

    return {
        "stats": {
            "total_vulnerabilities": total_vulns,
            "critical_risks": critical_risks,
            "total_scans": len(all_missions),
            "unique_targets": unique_targets
        },
        "ai": ai_config
    }

@app.get("/", response_class=HTMLResponse)
async def read_root():
    # Change to serve the new, comprehensive dashboard.html
    dashboard_file_path = TEMPLATE_DIR / "dashboard.html"
    if not dashboard_file_path.exists():
        raise HTTPException(status_code=404, detail="Error: dashboard.html not found in templates directory")
    return HTMLResponse(dashboard_file_path.read_text(encoding="utf-8"))

@app.post("/missions/")
async def create_mission(
    request: MissionRequest, 
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user)
):
    if AUTH_AVAILABLE:
        db_target = db.query(DBTarget).filter((DBTarget.ip == request.target) | (DBTarget.domain == request.target)).first()
        if not db_target:
            is_ip = re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", request.target)
            db_target = DBTarget(ip=request.target if is_ip else None, domain=request.target if not is_ip else None)
            db.add(db_target)
            db.commit()
            db.refresh(db_target)

    mission_id = await manager.start_mission(request.target, request.description, request.selected_tools, mode=request.mode)

    if AUTH_AVAILABLE:
        db_scan = DBScan(
            uuid=mission_id, 
            target_id=db_target.id, 
            user_id=current_user.id,
            status="running"
        )
        db.add(db_scan)
        db.commit()
    
    return {"mission_id": mission_id}

@app.get("/api/tools/installed")
async def get_installed_tools():
    installer = ToolInstaller(ShellTool())
    return installer.get_installed_tools()

@app.post("/api/settings/scan-models")
async def scan_models(data: Dict[str, str] = Body(...)):
    provider = data.get("provider")
    api_key = data.get("api_key")
    base_url = data.get("base_url")
    
    models = await llm_client.get_available_models(provider, api_key, base_url)
    return {"models": models}

@app.post("/api/tools/{name}/refresh_args")
async def refresh_tool_args(name: str):
    """Force refresh of tool arguments by parsing help output via AI."""
    if not SYSTEM_SETTINGS.get("api_key") and SYSTEM_SETTINGS.get("ai_provider") != "ollama":
         raise HTTPException(status_code=400, detail="AI not configured")
    
    try:
        # Initialize installer with AI service
        installer = ToolInstaller(ShellTool(), llm_client)
        updated_tool = await installer.refresh_tool_arguments(name)
        return updated_tool
    except Exception as e:
        logger.error(f"Error refreshing args: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/tools/execute")
async def execute_tool(request: Dict[str, Any] = Body(...)):
    tool_name = request.get("name")
    args = request.get("args", {})
    target = args.get("target") or args.get("url") or args.get("domain") or "local"
    
    # Use the dynamic executor logic to build the command
    # We start a mission to track this execution
    mission_id = await manager.start_mission(
        target=target,
        description=f"Manual execution of {tool_name}",
        selected_tools=[tool_name],
        mode="Tool Execution",
        tool_params=args
    )
    return {"mission_id": mission_id}

@app.get("/api/tools/{name}/status")
async def check_tool_status(name: str):
    """Check if a tool is installed and executable."""
    is_installed = registry.is_installed(name)
    return {"name": name, "installed": is_installed}

@app.post("/api/tools/install")
async def install_tool(request: Dict[str, str] = Body(...)):
    url = request.get("url")
    if not url:
        raise HTTPException(status_code=400, detail="URL required")
    
    mission_id = await manager.start_mission(
        target=url,
        description=f"Installing tool from {url}",
        selected_tools=[],
        mode="installation"
    )
    
    return {"mission_id": mission_id, "status": "started"}

@app.post("/missions/{mission_id}/stop")
async def stop_mission(mission_id: str):
    await manager.stop_mission(mission_id)
    return {"status": "stopped"}

@app.post("/missions/{mission_id}/command")
async def execute_manual_command(mission_id: str, request: CommandRequest):
    mission = manager.active_missions.get(mission_id)
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found or not running")
    
    shell = mission["shell"]
    command = request.command
    
    # Log the manual input
    log_entry = {"time": datetime.now().strftime("%H:%M:%S"), "level": "USER", "message": f"$ {command}"}
    mission["logs"].append(log_entry)
    
    # Execute
    result = await shell.execute(command)
    output = result.get("stdout", "") + result.get("stderr", "")
    if result.get("error"):
        output += f"\n[Error: {result['error']}]"
    
    # Log the output
    output_entry = {"time": datetime.now().strftime("%H:%M:%S"), "level": "TERM", "message": output}
    mission["logs"].append(output_entry)
    
    response = {"status": "executed", "output": output}
    
    # AI Error Recovery
    if result.get("returncode", 0) != 0 or "error" in output.lower() or "command not found" in output.lower():
        try:
            fix = await llm_client.fix_command(command, output)
            response["suggested_fix"] = fix
            # Log the suggestion
            suggestion_entry = {"time": datetime.now().strftime("%H:%M:%S"), "level": "AI", "message": f"Suggestion: {fix}"}
            mission["logs"].append(suggestion_entry)
        except Exception:
            pass

    return response

@app.websocket("/ws/missions/{mission_id}")
async def mission_websocket(websocket: WebSocket, mission_id: str):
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
    # Simple chat endpoint, separate from mission context
    response = await ai_service.get_response(request.prompt)
    return {"response": response}

@app.get("/api/settings")
async def get_settings():
    # Return runtime settings (SYSTEM_SETTINGS)
    return SYSTEM_SETTINGS

@app.post("/settings")
async def update_settings(settings: Dict[str, Any] = Body(...)):
    if "ai_provider" in settings: SYSTEM_SETTINGS["ai_provider"] = settings["ai_provider"]
    if "api_key" in settings: SYSTEM_SETTINGS["api_key"] = settings["api_key"]
    if "model_name" in settings: SYSTEM_SETTINGS["model_name"] = settings["model_name"]
    if "unrestricted_mode" in settings: SYSTEM_SETTINGS["unrestricted_mode"] = settings["unrestricted_mode"]
    
    # New settings
    if "gemini_api_key" in settings: SYSTEM_SETTINGS["gemini_api_key"] = settings["gemini_api_key"]
    if "safety_settings" in settings: SYSTEM_SETTINGS["safety_settings"] = settings["safety_settings"]
    
    save_settings_file()
    
    logger.info(f"Settings updated: {settings.keys()}")
    return {"status": "updated"}

@app.get("/notifications")
async def get_notifications():
    return notification_manager.get_all()

@app.post("/notifications/mark-read")
async def mark_notifications_read():
    notification_manager.mark_all_read()
    return {"status": "ok"}

@app.get("/api/stats", response_model=StatsResponse)
async def get_stats(db: Session = Depends(get_db)):
    # Calculate stats from in-memory history + active missions
    total_vulns = 0
    critical_risks = 0
    
    all_missions = list(manager.active_missions.values()) + manager.mission_history
    
    for m in all_missions:
        for f in m.get("findings", []):
            total_vulns += 1
            if f.get("severity", "").lower() in ["critical", "high"]:
                critical_risks += 1
                
    unique_targets = len(set(m["target"] for m in all_missions))

    return {
        "total_vulnerabilities": total_vulns,
        "critical_risks": critical_risks,
        "total_scans": len(all_missions),
        "unique_targets": unique_targets
    }

@app.get("/api/reports", response_model=List[ReportResponse])
async def get_reports():
    # Return real reports from history and active missions
    reports = []
    all_missions = list(manager.active_missions.values()) + manager.mission_history
    
    for m in all_missions:
        findings = m.get("findings", [])
        crit = len([f for f in findings if f.get("severity", "").lower() in ["critical", "high"]])
        
        # Calculate Risk Score (0-100)
        score = 100
        for f in findings:
            sev = f.get("severity", "").lower()
            if sev == "critical": score -= 25
            elif sev == "high": score -= 15
            elif sev == "medium": score -= 5
            elif sev == "low": score -= 1
        score = max(0, score)

        reports.append({
            "id": m["id"],
            "timestamp": m["start_time"],
            "target": m["target"],
            "vuln_count": len(findings),
            "critical_count": crit,
            "risk_score": score,
            "status": m.get("status", "unknown"),
            "port_count": 0 # Port counting would require parsing nmap output specifically
        })
    return sorted(reports, key=lambda x: x["timestamp"], reverse=True)

@app.get("/api/reports/{report_id}")
async def get_report_detail(report_id: str):
    # Find mission in active or history
    mission = manager.active_missions.get(report_id)
    if not mission:
        for m in manager.mission_history:
            if m["id"] == report_id:
                mission = m
                break
    
    if not mission:
        raise HTTPException(status_code=404, detail="Report not found")

    return {
        "id": mission["id"],
        "target": mission["target"],
        "scan_duration": "In Progress" if mission["status"] == "running" else "Completed",
        "vulnerabilities": mission.get("findings", []),
        "logs": mission.get("logs", [])
    }

@app.get("/api/reports/{report_id}/export")
async def export_report(report_id: str, format: str = "json"):
    # Find mission
    mission = manager.active_missions.get(report_id)
    if not mission:
        for m in manager.mission_history:
            if m["id"] == report_id:
                mission = m
                break
    
    if not mission:
        raise HTTPException(status_code=404, detail="Report not found")

    if format == "json":
        return {
            "id": mission["id"],
            "target": mission["target"],
            "summary": {
                "vuln_count": len(mission.get("findings", [])),
                "duration": "Completed"
            },
            "findings": mission.get("findings", []),
            "phases": mission.get("phases", []), # Include raw data
            "logs": mission.get("logs", [])
        }

    elif format == "csv":
        # Create CSV of findings
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Severity", "Title", "Location", "Description", "CVSS", "CVE", "Tool"])
        
        for f in mission.get("findings", []):
            writer.writerow([
                f.get("severity", "unknown"),
                f.get("title", "Untitled"),
                f.get("location", "unknown"),
                f.get("description", ""),
                f.get("cvss", ""),
                f.get("cve", ""),
                f.get("tool", "")
            ])
        
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=report-{report_id}.csv"}
        )

    elif format == "html":
        html_content = generate_html_report(mission)
        return HTMLResponse(content=html_content)

    else:
        raise HTTPException(status_code=400, detail="Unsupported format")

@app.get("/api/missions/{mission_id}/logs/download")
async def download_logs(mission_id: str):
    # Find mission
    mission = manager.active_missions.get(mission_id)
    if not mission:
        for m in manager.mission_history:
            if m["id"] == mission_id:
                mission = m
                break
    
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    # Format logs as text
    log_text = f"Mission Log: {mission['target']}\nID: {mission['id']}\n"
    log_text += "="*50 + "\n"
    
    for log in mission.get("logs", []):
        log_text += f"[{log['time']}] [{log['level']}] {log['message']}\n"

    return PlainTextResponse(
        log_text,
        headers={"Content-Disposition": f"attachment; filename=mission-{mission_id}.log"}
    )

@app.get("/api/resources")
async def get_system_resources():
    try:
        if psutil is None:
            return {"cpu": 0, "memory": 0, "network": 0, "api_credits": 0}

        cpu = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory().percent
        
        # Real network bandwidth calculation
        net_1 = psutil.net_io_counters()
        await asyncio.sleep(0.5)
        net_2 = psutil.net_io_counters()
        
        # KB/s calculation
        kb_sent = (net_2.bytes_sent - net_1.bytes_sent) / 1024
        kb_recv = (net_2.bytes_recv - net_1.bytes_recv) / 1024
        network_load = min(100, int((kb_sent + kb_recv) / 10)) # Normalize to 0-100 scale

        return {
            "cpu": cpu,
            "memory": memory,
            "network": network_load,
            "api_credits": 0 # Real credits would require specific LLM billing API integration
        }
    except Exception:
        return {"cpu": 0, "memory": 0, "network": 0, "api_credits": 0}

@app.get("/health")
async def health():
    return {"status": "healthy"}
