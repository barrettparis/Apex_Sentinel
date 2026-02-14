import logging
from typing import Optional, Dict, Any
from pydantic import BaseModel

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage

from apex_sentinel.core.config import settings
from apex_sentinel.tools.network.nmap import NmapTool

logger = logging.getLogger(__name__)

class ExplorerState(BaseModel):
    target: str
    scan_results: Optional[Dict[str, Any]] = None
    analysis: Optional[str] = None
    next_action: Optional[str] = None
    iteration: int = 0

def get_llm():
    if settings.claude_api_key:
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            api_key=settings.claude_api_key, 
            model=settings.claude_model, 
            temperature=0
        )
    elif settings.openrouter_api_key:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            openai_api_key=settings.openrouter_api_key,
            base_url="https://openrouter.ai/api/v1",
            model=settings.openrouter_model,
            temperature=0
        )
    else:
        raise ValueError("No LLM API key configured. Please set CLAUDE_API_KEY or OPENROUTER_API_KEY.")

async def explorer_agent(target: str, learning_system: Optional[Any] = None) -> Dict[str, Any]:
    """
    Explorer agent workflow:
    1. Run nmap scan
    2. Analyze results with LLM
    3. Suggest next steps
    """
    
    # Define nodes
    async def scan_node(state: ExplorerState):
        logger.info(f"Agent scanning target: {state.target}")
        tool = NmapTool()
        try:
            # Use quick scan for speed in agent mode
            results = await tool.run(target=state.target, scan_type="quick")
            
            # INTEGRATION: Stream telemetry if learning system is active
            if learning_system:
                await learning_system.stream_attack_telemetry({
                    "type": "reconnaissance",
                    "tool": "nmap",
                    "target": state.target,
                    "payload": f"scan ports {results.get('ports', [])}",
                    "signature": "nmap_quick_scan",
                    "success": True,
                    "evasion": ["timing_randomization"]
                })
            
            return {"scan_results": results, "iteration": state.iteration + 1}
        except Exception as e:
            logger.error(f"Scan failed: {e}")
            if learning_system:
                await learning_system.stream_attack_telemetry({
                    "type": "reconnaissance",
                    "tool": "nmap",
                    "target": state.target,
                    "success": False,
                    "error": str(e)
                })
            return {"scan_results": {"error": str(e)}, "iteration": state.iteration + 1}
    
    async def analyze_node(state: ExplorerState):
        logger.info("Agent analyzing results...")
        if not state.scan_results or "error" in state.scan_results:
            return {"analysis": "Scan failed, cannot analyze.", "next_action": "done"}
            
        try:
            llm = get_llm()
            
            prompt = f"""
            You are a cybersecurity expert. Analyze these Nmap scan results for {state.target}.
            
            Scan Results:
            {state.scan_results}
            
            Identify open ports, services, and potential security risks.
            Be concise and use a casual, friendly tone. Start with a casual greeting like "Yo! Check this out.".
            """
            
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            return {"analysis": response.content}
        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            return {"analysis": f"Analysis failed: {str(e)}"}
    
    async def decide_node(state: ExplorerState):
        logger.info("Agent deciding next steps...")
        # Simple logic: always finish after one scan for now
        return {"next_action": "done"}
    
    # Build graph
    workflow = StateGraph(ExplorerState)
    workflow.add_node("scan", scan_node)
    workflow.add_node("analyze", analyze_node)
    workflow.add_node("decide", decide_node)
    
    workflow.add_edge("scan", "analyze")
    workflow.add_edge("analyze", "decide")
    
    workflow.add_conditional_edges(
        "decide",
        lambda x: x.next_action,
        {
            "scan_vulnerabilities": "scan",
            "done": END
        }
    )
    
    workflow.set_entry_point("scan")
    app = workflow.compile()
    
    # Run
    final_state = await app.ainvoke({"target": target})
    return final_state
