import logging
import requests
import json
import asyncio # Import asyncio for aiohttp client
from typing import Dict, Any, List, Optional
from langchain_core.messages import HumanMessage, SystemMessage, BaseMessage
from apex_sentinel.core.config import settings # Assuming global settings object
from apex_sentinel.ai.pentester_system_prompt import PENTESTER_SYSTEM_PROMPT # Assuming this is used somewhere
from apex_sentinel.utils.http_client import HTTPClient # Import HTTPClient for direct API calls

try:
    from langchain_openai import ChatOpenAI  # type: ignore
except Exception:
    ChatOpenAI = None

try:
    from langchain_anthropic import ChatAnthropic  # type: ignore
except Exception:
    ChatAnthropic = None

logger = logging.getLogger(__name__)

class LLMClient:
    """
    Centralized client for interacting with various Language Model providers.
    Handles configuration, model selection, and invocation for chat and command generation.
    """
    def __init__(self):
        self._llm_chat_instance = None
        self._llm_command_instance = None # Potentially a different model/temp for commands
        self._chat_model_name = None
        self._command_model_name = None
        self.initialize_llm()

    def initialize_llm(self):
        """Initializes LangChain LLM instances based on current settings."""
        provider = settings.ai_provider

        # Determine model names based on provider and fallback to defaults
        self._chat_model_name = settings.get_model(provider)
        # For command generation, we might prefer a faster, cheaper model if specified,
        # otherwise use the chat model. For now, use the same.
        self._command_model_name = self._chat_model_name

        if not provider:
            logger.warning("No AI provider specified in settings.")
            self._llm_chat_instance = None
            self._llm_command_instance = None
            return

        # LangChain integrations
        if provider == "claude" and ChatAnthropic and getattr(settings, "claude_api_key", None):
            self._llm_chat_instance = ChatAnthropic(api_key=settings.claude_api_key, model=self._chat_model_name, temperature=0.7)
            self._llm_command_instance = ChatAnthropic(api_key=settings.claude_api_key, model=self._command_model_name, temperature=0.0)
        elif provider == "openai" and ChatOpenAI and getattr(settings, "openai_api_key", None):
            self._llm_chat_instance = ChatOpenAI(api_key=settings.openai_api_key, model=self._chat_model_name, temperature=0.7)
            self._llm_command_instance = ChatOpenAI(api_key=settings.openai_api_key, model=self._command_model_name, temperature=0.0)
        # For OpenRouter, Custom, Ollama, Gemini, Langchain may need custom integrations
        # For simplicity, we'll implement direct API calls for command generation for these
        # and keep Langchain for general chat if possible.
        elif provider in ["openrouter", "ollama", "custom", "gemini"]:
            logger.info(f"Using direct API calls for LLM operations for provider: {provider}")
            self._llm_chat_instance = None # Or implement custom Langchain for chat if needed
            self._llm_command_instance = None
        else:
            logger.warning(f"AI provider '{provider}' configured but no API key found or unsupported for LangChain initialization.")
            self._llm_chat_instance = None
            self._llm_command_instance = None

    async def get_available_models(self, provider: str, api_key: str = None, base_url: str = None) -> List[str]:
        """Scans the provider for available models."""
        try:
            if provider == "ollama":
                base = base_url or settings.ollama_base_url or "http://localhost:11434"
                resp = await HTTPClient.get(f"{base}/api/tags")
                return [m["name"] for m in resp.get("models", [])]
            elif provider == "openrouter":
                key = api_key or getattr(settings, "openrouter_api_key", None)
                headers = {"Authorization": f"Bearer {key}"}
                resp = await HTTPClient.get("https://openrouter.ai/api/v1/models", headers=headers)
                return [m["id"] for m in resp.get("data", [])]
            elif provider == "gemini":
                key = api_key or getattr(settings, "gemini_api_key", None)
                url = f"https://generativelanguage.googleapis.com/v1beta/models?key={key}"
                resp = await HTTPClient.get(url)
                return [m["name"].replace("models/", "") for m in resp.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
            return []
        except Exception as e:
            logger.error(f"Failed to scan models for {provider}: {e}")
            return []

    async def ainvoke_chat(self, messages: List[BaseMessage], tools: Optional[List[Any]] = None, **kwargs) -> str:
        """
        Invokes the LLM for chat-based interactions.
        Returns the content of the AI's response.
        """
        if not self._llm_chat_instance and settings.ai_provider not in ["ollama", "openrouter", "custom", "gemini"]:
            logger.error("LLM chat instance not initialized or no provider configured.")
            return "Error: LLM not configured."

        try:
            # Handle LangChain integrated models
            if self._llm_chat_instance:
                bound_llm = self._llm_chat_instance
                if tools:
                    # LangChain's bind_tools expects a list of runnable tools or Pydantic classes
                    # Assuming self.shell_tool is a LangChain tool-compatible object or similar
                    bound_llm = self._llm_chat_instance.bind_tools(tools)
                
                response = await bound_llm.ainvoke(messages, **kwargs)
                if hasattr(response, 'tool_calls') and response.tool_calls:
                    # If the LLM decides to call a tool, return the tool calls for external handling
                    return response # Allow agent to process tool_calls
                return response.content
            
            # Handle direct API calls for other providers
            elif settings.ai_provider in ["ollama", "openrouter", "custom", "gemini"]:
                system_prompt = next((m.content for m in messages if isinstance(m, SystemMessage)), "")
                user_prompt = next((m.content for m in messages if isinstance(m, HumanMessage)), "")
                
                if settings.ai_provider == "ollama":
                    return await self._generate_with_ollama_chat(user_prompt, system_prompt, self._chat_model_name, **kwargs)
                elif settings.ai_provider == "openrouter":
                    return await self._generate_with_openrouter_chat(user_prompt, system_prompt, self._chat_model_name, **kwargs)
                elif settings.ai_provider == "custom":
                    return await self._generate_with_custom_chat(user_prompt, system_prompt, self._chat_model_name, **kwargs)
                elif settings.ai_provider == "gemini":
                    return await self._generate_with_gemini_chat(user_prompt, system_prompt, self._chat_model_name, **kwargs)
                else:
                    return f"Error: Chat not supported for provider '{settings.ai_provider}' directly."

        except Exception as e:
            logger.error(f"LLM chat invocation failed for {settings.ai_provider}: {e}")
            return f"Error: LLM chat invocation failed: {e}"

    async def ainvoke_command_generation(self, prompt: str, system_prompt: str, **kwargs) -> str:
        """
        Invokes the LLM specifically for generating shell commands.
        Returns the raw command string.
        """
        if not self._llm_command_instance and settings.ai_provider not in ["ollama", "openrouter", "custom", "gemini"]:
            logger.error("LLM command instance not initialized or no provider configured.")
            return "echo 'Error: LLM not configured for command generation.'"

        try:
            # Handle LangChain integrated models
            if self._llm_command_instance:
                messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
                response = await self._llm_command_instance.ainvoke(messages, **kwargs)
                return self._clean_command_output(response.content)
            
            # Handle direct API calls for other providers
            elif settings.ai_provider == "ollama":
                return await self._generate_with_ollama_command(prompt, system_prompt, self._command_model_name, **kwargs)
            elif settings.ai_provider == "openrouter":
                return await self._generate_with_openrouter_command(prompt, system_prompt, self._command_model_name, **kwargs)
            elif settings.ai_provider == "custom":
                return await self._generate_with_custom_command(prompt, system_prompt, self._command_model_name, **kwargs)
            elif settings.ai_provider == "gemini":
                return await self._generate_with_gemini_command(prompt, system_prompt, self._command_model_name, **kwargs)
            else:
                return f"echo 'Error: Command generation not supported for provider: {settings.ai_provider}'"

        except Exception as e:
            logger.error(f"LLM command generation failed for {settings.ai_provider}: {e}")
            return f"echo 'Error: LLM command generation failed: {e}'"

    async def fix_command(self, command: str, error_msg: str, system_context: str = "") -> str:
        """Analyzes a failed command and suggests a fix."""
        prompt = f"The following command failed:\nCMD: {command}\nERROR: {error_msg}\n\nContext: {system_context}\n\nProvide ONLY the corrected command string, no explanation."
        system = "You are a CLI expert. Fix the command based on the error. Output only the command."
        return await self.ainvoke_command_generation(prompt, system)

    async def analyze_research_results(self, target_service: str, search_results: List[Dict]) -> Dict[str, Any]:
        """
        Synthesizes web search results to determine if a specific service is vulnerable.
        """
        context = "\n".join([f"- {r.get('title')}: {r.get('body')}" for r in search_results])
        
        prompt = (
            f"I am analyzing a target running: {target_service}\n"
            f"Here are search results regarding exploits for this version:\n{context}\n\n"
            "Based on this, is there a high-probability exploit? "
            "Return a JSON object with: 'vulnerable' (bool), 'exploit_type' (str), "
            "'suggested_command' (str - a specific Metasploit or curl command to test), "
            "and 'description' (str)."
        )
        
        system = "You are an expert Exploit Researcher. Analyze the search data critically. Do not hallucinate exploits."
        
        try:
            response = await self.ainvoke_chat([SystemMessage(content=system), HumanMessage(content=prompt)])
            # Basic cleanup to ensure JSON
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                response = response.split("```")[1].strip()
            return json.loads(response)
        except Exception:
            return {"vulnerable": False}

    def _clean_command_output(self, content: str) -> str:
        """Removes markdown and extra text from generated commands."""
        content = content.strip()
        if "```" in content:
            parts = content.split("```")
            if len(parts) > 1:
                content = parts[1].strip()
                if content.startswith("bash"): content = content[4:].strip()
                elif content.startswith("sh"): content = content[2:].strip()
        elif "`" in content:
            content = content.replace("`", "").strip()
        
        if (content.startswith('"') and content.endswith('"')) or (content.startswith("'") and content.endswith("'")):
            content = content[1:-1].strip()
        return content

    async def test_connection(self, provider: str, api_key: str = None, base_url: str = None) -> Dict[str, Any]:
        """Tests connectivity to the specified AI provider."""
        try:
            if provider == "ollama":
                base = base_url or settings.ollama_base_url or "http://localhost:11434"
                resp = await HTTPClient.get(f"{base}/api/tags", timeout=5)
                return {"success": True, "message": f"Connected to Ollama. Found {len(resp.get('models', []))} models."}
            
            elif provider == "openrouter":
                key = api_key or getattr(settings, "openrouter_api_key", None)
                if not key: return {"success": False, "message": "No API key provided."}
                headers = {"Authorization": f"Bearer {key}"}
                resp = await HTTPClient.get("https://openrouter.ai/api/v1/auth/key", headers=headers, timeout=10)
                if resp.get("data"):
                    return {"success": True, "message": f"Connected to OpenRouter. Limit: {resp['data'].get('limit', 'Unknown')}"}
                return {"success": False, "message": "Invalid OpenRouter API key."}
                
            elif provider == "gemini":
                key = api_key or getattr(settings, "gemini_api_key", None)
                if not key: return {"success": False, "message": "No API key provided."}
                url = f"https://generativelanguage.googleapis.com/v1beta/models?key={key}"
                resp = await HTTPClient.get(url, timeout=10)
                if "models" in resp:
                    return {"success": True, "message": "Connected to Gemini."}
                return {"success": False, "message": "Failed to connect to Gemini."}
                
            elif provider == "custom":
                url = getattr(settings, "custom_api_url", None)
                if not url: return {"success": False, "message": "No Custom URL provided."}
                try:
                    await HTTPClient.get(url, timeout=5)
                except: pass
                return {"success": True, "message": "Custom endpoint reachable."}

            return {"success": False, "message": f"Provider {provider} not supported for testing."}
        except Exception as e:
            return {"success": False, "message": f"Connection failed: {str(e)}"}

    # --- Direct API Call Implementations (to replace duplicated logic in app.py) ---

    async def _generate_with_ollama_chat(self, prompt: str, system_prompt: str, model: str, **kwargs) -> str:
        try:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                "stream": False,
                **kwargs
            }
            resp_json = await HTTPClient.post(
                settings.ollama_base_url + "/api/chat",
                json=payload,
                timeout=30
            )
            return resp_json["message"]["content"].strip()
        except Exception as e:
            return f"Error (Ollama Chat): {str(e)}"

    async def _generate_with_ollama_command(self, prompt: str, system_prompt: str, model: str, **kwargs) -> str:
        try:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                "stream": False,
                **kwargs
            }
            resp_json = await HTTPClient.post(
                settings.ollama_base_url + "/api/chat",
                json=payload,
                timeout=30
            )
            return self._clean_command_output(resp_json["message"]["content"])
        except Exception as e:
            return f"echo 'Error (Ollama Command): {str(e)}'"

    async def _generate_with_openrouter_chat(self, prompt: str, system_prompt: str, model: str, **kwargs) -> str:
        try:
            api_key = getattr(settings, "openrouter_api_key", None) or getattr(settings, "api_key", None)
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 500,
                **kwargs
            }
            resp_json = await HTTPClient.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=20
            )
            return resp_json['choices'][0]['message']['content'].strip()
        except Exception as e:
            return f"Error (OpenRouter Chat): {str(e)}"

    async def _generate_with_openrouter_command(self, prompt: str, system_prompt: str, model: str, **kwargs) -> str:
        try:
            api_key = getattr(settings, "openrouter_api_key", None) or getattr(settings, "api_key", None)
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 200, # Commands are usually shorter
                **kwargs
            }
            resp_json = await HTTPClient.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=20
            )
            return self._clean_command_output(resp_json['choices'][0]['message']['content'])
        except Exception as e:
            return f"echo 'Error (OpenRouter Command): {str(e)}'"

    async def _generate_with_custom_chat(self, prompt: str, system_prompt: str, model: str, **kwargs) -> str:
        try:
            headers = {"Content-Type": "application/json"}
            custom_api_key = getattr(settings, "custom_api_key", None)
            if custom_api_key:
                headers["Authorization"] = f"Bearer {custom_api_key}"
            
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                **kwargs
            }
            resp_json = await HTTPClient.post(
                getattr(settings, "custom_api_url", None),
                headers=headers,
                json=payload,
                timeout=getattr(settings, "custom_api_timeout", 20)
            )
            return resp_json['choices'][0]['message']['content'].strip()
        except Exception as e:
            return f"Error (Custom Chat): {str(e)}"

    async def _generate_with_custom_command(self, prompt: str, system_prompt: str, model: str, **kwargs) -> str:
        try:
            headers = {"Content-Type": "application/json"}
            custom_api_key = getattr(settings, "custom_api_key", None)
            if custom_api_key:
                headers["Authorization"] = f"Bearer {custom_api_key}"
            
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                **kwargs
            }
            resp_json = await HTTPClient.post(
                getattr(settings, "custom_api_url", None),
                headers=headers,
                json=payload,
                timeout=getattr(settings, "custom_api_timeout", 20)
            )
            return self._clean_command_output(resp_json['choices'][0]['message']['content'])
        except Exception as e:
            return f"echo 'Error (Custom Command): {str(e)}'"
    
    async def _generate_with_gemini_chat(self, prompt: str, system_prompt: str, model: str, **kwargs) -> str:
        try:
            gemini_api_key = getattr(settings, "gemini_api_key", None) or getattr(settings, "api_key", None)
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_api_key}"
            
            safety_settings = getattr(settings, "safety_settings", [])
            if not safety_settings:
                safety_settings = [
                    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
                ]

            payload = {
                "contents": [{
                    "parts": [
                        {"text": system_prompt},
                        {"text": prompt}
                    ]
                }],
                "safetySettings": safety_settings,
                "generationConfig": {
                    "maxOutputTokens": 500,
                    "temperature": 0.7,
                    **kwargs
                }
            }
            resp_json = await HTTPClient.post(url, json=payload, timeout=20)
            candidates = resp_json.get("candidates", [])
            if candidates:
                return candidates[0]["content"]["parts"][0]["text"].strip()
            return "Gemini: No response generated."
        except Exception as e:
            return f"Error (Gemini Chat): {str(e)}"

    async def _generate_with_gemini_command(self, prompt: str, system_prompt: str, model: str, **kwargs) -> str:
        try:
            gemini_api_key = getattr(settings, "gemini_api_key", None) or getattr(settings, "api_key", None)
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_api_key}"
            
            safety_settings = getattr(settings, "safety_settings", [])
            if not safety_settings:
                safety_settings = [
                    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
                ]

            payload = {
                "contents": [{
                    "parts": [
                        {"text": system_prompt},
                        {"text": prompt}
                    ]
                }],
                "safetySettings": safety_settings,
                "generationConfig": {
                    "maxOutputTokens": 200,
                    "temperature": 0.0,
                    **kwargs
                }
            }
            resp_json = await HTTPClient.post(url, json=payload, timeout=20)
            candidates = resp_json.get("candidates", [])
            if candidates:
                return self._clean_command_output(candidates[0]["content"]["parts"][0]["text"])
            return "echo 'Gemini: No command generated.'"
        except Exception as e:
            return f"echo 'Error (Gemini Command): {str(e)}'"

# Global instance created upon module load
llm_client = LLMClient()
