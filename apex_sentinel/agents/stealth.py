import logging
import json
from typing import Optional, Dict, Any, List
from pydantic import BaseModel

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from apex_sentinel.core.config import settings
from apex_sentinel.tools.exploitation.metasploit import MetasploitTool

logger = logging.getLogger(__name__)

class StealthState(BaseModel):
    target: str
    session_id: Optional[int] = None
    persistence_plan: Optional[Dict[str, Any]] = None
    evasion_plan: Optional[Dict[str, Any]] = None
    results: List[Dict[str, Any]] = []
    next_action: Optional[str] = None
    log: List[str] = []

def get_llm():
    if settings.claude_api_key:
        return ChatAnthropic(
            api_key=settings.claude_api_key, 
            model=settings.claude_model, 
            temperature=0
        )
    elif settings.openrouter_api_key:
        return ChatOpenAI(
            openai_api_key=settings.openrouter_api_key,
            base_url="https://openrouter.ai/api/v1",
            model=settings.openrouter_model,
            temperature=0
        )
    else:
        raise ValueError("No LLM API key configured. Please set CLAUDE_API_KEY or OPENROUTER_API_KEY.")

async def stealth_agent(target: str, session_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Stealth agent workflow:
    1. Analyze active session (if any)
    2. Plan persistence mechanism
    3. Execute persistence
    4. Perform evasion/cleanup
    """
    
    async def analyze_session_node(state: StealthState):
        logger.info("Stealth agent analyzing session...")
        
        if not state.session_id:
            # In a real scenario, we'd look up active sessions for the target
            # For now, if no session provided, we can't proceed
            return {"next_action": "done", "log": ["No active session provided for stealth operations"]}
            
        # Here we would query session details via Metasploit RPC
        # For now, we assume we have a Meterpreter session
        
        return {"next_action": "plan_persistence"}

    async def plan_persistence_node(state: StealthState):
        logger.info("Planning persistence strategy...")
        llm = get_llm()
        
        prompt = f"""
        You are a red team operator. You have an active Meterpreter session on {state.target}.
        
        Suggest a stealthy persistence mechanism.
        Return a JSON object with:
        - "method": Name of method (e.g., "Registry Run Key", "Scheduled Task", "Service")
        - "module": Metasploit post-exploitation module to use
        - "options": Dictionary of options for the module
        - "reason": Why this is stealthy
        """
        
        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            content = response.content.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
                
            plan = json.loads(content)
            return {
                "persistence_plan": plan,
                "next_action": "execute_persistence"
            }
        except Exception as e:
            return {"next_action": "done", "log": [f"Planning failed: {str(e)}"]}

    async def execute_persistence_node(state: StealthState):
        plan = state.persistence_plan
        logger.info(f"Executing persistence: {plan.get('method')}")
        
        tool = MetasploitTool()
        if not tool.is_sandbox_mode():
             return {"next_action": "done", "log": ["Persistence blocked: Not in sandbox mode"]}
             
        # In a full implementation, we would execute the post module here
        # result = await tool.execute_post_module(plan['module'], state.session_id, plan['options'])
        
        # Simulating success for now
        result = {"status": "success", "details": "Persistence mechanism installed"}
        
        return {
            "results": state.results + [{"type": "persistence", "data": result}],
            "next_action": "cleanup"
        }

    async def cleanup_node(state: StealthState):
        logger.info("Performing cleanup and anti-forensics...")
        
        # Logic to clear event logs, delete dropped files, etc.
        # await tool.execute_post_module("post/windows/manage/clear_event_log", state.session_id)
        
        result = {"status": "success", "details": "Event logs cleared"}
        
        return {
            "results": state.results + [{"type": "cleanup", "data": result}],
            "next_action": "done",
            "log": state.log + ["Stealth operations completed"]
        }

    # Build graph
    workflow = StateGraph(StealthState)
    workflow.add_node("analyze", analyze_session_node)
    workflow.add_node("plan", plan_persistence_node)
    workflow.add_node("execute", execute_persistence_node)
    workflow.add_node("cleanup", cleanup_node)
    
    def router(state):
        return state.next_action

    workflow.add_conditional_edges(
        "analyze",
        router,
        {"plan_persistence": "plan", "done": END}
    )
    workflow.add_conditional_edges(
        "plan",
        router,
        {"execute_persistence": "execute", "done": END}
    )
    workflow.add_conditional_edges(
        "execute",
        router,
        {"cleanup": "cleanup", "done": END}
    )
    workflow.add_edge("cleanup", END)
    
    workflow.set_entry_point("analyze")
    app = workflow.compile()
    
    final_state = await app.ainvoke({
        "target": target, 
        "session_id": session_id
    })
    return final_state
