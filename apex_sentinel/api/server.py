import asyncio
import json
import logging
import uuid
import random
import re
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
    async def execute_system_command(self, command: str) -> str:
        logger.info(f"AI Executing command: {command}")
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            output = stdout.decode() + stderr.decode()
            return output.strip() if output.strip() else "[Command executed successfully with no output]"
        except Exception as e:
            return f"Error executing command: {e}"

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

        system_prompt = """You are Apex Sentinel, an advanced offensive security AI assistant. 
You have permission to execute terminal commands on the host system to perform reconnaissance, scanning, and testing.
To execute a command, output it inside a special block like this:
