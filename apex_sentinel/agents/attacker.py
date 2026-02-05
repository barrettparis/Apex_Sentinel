import logging
import json
from typing import List, Dict, Any, Optional
from pydantic import BaseModel

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from apex_sentinel.core.config import settings
from apex_sentinel.tools.exploitation.metasploit import MetasploitTool

logger = logging.getLogger(__name__)

class AttackerState(BaseModel):
    target: str
    vulnerabilities: List[Dict[str, Any]]
    exploit_plan: Optional[Dict[str, Any]] = None
    exploit_result: Optional[Dict[str, Any]] = None
    log: List[str] = []
    next_action: Optional[str] = None

def get_llm():
    if settings.openai_api_key:
        return ChatOpenAI(api_key=settings.openai_api_key.get_secret_value(), model="gpt-4o-mini", temperature=0)
    elif settings.anthropic_api_key:
        return ChatAnthropic(api_key=settings.anthropic_api_key.get_secret_value(), model="claude-3-sonnet-20240229", temperature=0)
    else:
        raise ValueError("No LLM API key configured.")

async def attacker_agent(target: str, vulnerabilities: List[Dict[str, Any]], learning_system: Optional[Any] = None) -> Dict[str, Any]:
    """
    Attacker Agent Workflow:
    1. Analyze Vulnerabilities (LLM) -> Select Exploit
    2. Plan Attack (LLM) -> Configure Module
    3. Execute Attack (Metasploit)
    4. Verify Success
    """
    
    async def analyze_node(state: AttackerState):
        logger.info("Attacker analyzing vulnerabilities...")
        if not state.vulnerabilities:
            return {"log": ["No vulnerabilities to exploit"], "next_action": "done"}
            
        llm = get_llm()
        
        # Summarize vulns for LLM
        vuln_summary = json.dumps(state.vulnerabilities[:10], indent=2) # Limit context
        
        prompt = f"""
        You are an expert penetration tester.
        Target: {state.target}
        Vulnerabilities:
        {vuln_summary}
        
        Task: Identify the most promising vulnerability for Remote Code Execution (RCE).
        Select a corresponding Metasploit module.
        
        Return a JSON object ONLY:
        {{
            "cve_id": "CVE-XXXX-XXXX",
            "module": "exploit/path/to/module",
            "payload": "cmd/unix/reverse_netcat",
            "reason": "Why this is the best choice",
            "options": {{ "LPORT": 4444 }}
        }}
        
        If no viable exploit exists, return {{ "module": null }}.
        """
        
        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            content = response.content.strip()
            # Basic cleanup if LLM adds markdown blocks
            if content.startswith("```json"):
                content = content[7:-3]
            
            plan = json.loads(content)
            
            if not plan.get("module"):
                return {
                    "log": ["No viable exploit found by AI analysis"],
                    "next_action": "done"
                }
                
            return {
                "exploit_plan": plan,
                "log": [f"Selected strategy: {plan.get('module')} for {plan.get('cve_id')}"],
                "next_action": "execute"
            }
        except Exception as e:
            logger.error(f"Planning failed: {e}")
            return {"log": [f"Planning error: {str(e)}"], "next_action": "done"}

    async def execute_node(state: AttackerState):
        logger.info("Executing exploit...")
        plan = state.exploit_plan
        tool = MetasploitTool()
        
        try:
            result = await tool.execute(
                target=state.target,
                module=plan.get("module"),
                options=plan.get("options", {})
            )
            
            success = False
            if "job_id" in result:
                success = True
                # In a real scenario, we'd wait and check sessions
            
            # Telemetry
            if learning_system:
                await learning_system.stream_attack_telemetry({
                    "type": "exploitation",
                    "tool": "metasploit",
                    "target": state.target,
                    "payload": plan.get("module"),
                    "success": success
                })
            
            return {
                "exploit_result": result,
                "log": [f"Exploit execution status: {result.get('status', 'failed')}"],
                "next_action": "done"
            }
            
        except Exception as e:
            return {
                "exploit_result": {"error": str(e)},
                "log": [f"Execution failed: {str(e)}"],
                "next_action": "done"
            }

    # Build Graph
    workflow = StateGraph(AttackerState)
    workflow.add_node("analyze", analyze_node)
    workflow.add_node("execute", execute_node)
    
    workflow.add_edge("analyze", "execute") # Simplified flow
    
    workflow.add_conditional_edges(
        "analyze",
        lambda x: x.next_action,
        {
            "execute": "execute",
            "done": END
        }
    )
    workflow.add_edge("execute", END)
    
    workflow.set_entry_point("analyze")
    app = workflow.compile()
    
    final_state = await app.ainvoke({
        "target": target,
        "vulnerabilities": vulnerabilities
    })
    
    # Flatten result for orchestrator
    return {
        "success": "job_id" in (final_state.get("exploit_result") or {}),
        "exploit_plan": final_state.get("exploit_plan"),
        "exploit_result": final_state.get("exploit_result"),
        "log": final_state.get("log")
    }
