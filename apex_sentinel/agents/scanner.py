import logging
from typing import Optional, Dict, Any, List
from pydantic import BaseModel

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from apex_sentinel.core.config import settings
from apex_sentinel.tools.web.nuclei import NucleiTool

logger = logging.getLogger(__name__)

class ScannerState(BaseModel):
    target: str
    scan_results: Optional[Dict[str, Any]] = None
    vulnerabilities: List[Dict[str, Any]] = []
    analysis: Optional[str] = None
    next_action: Optional[str] = None

def get_llm():
    if settings.openai_api_key:
        return ChatOpenAI(api_key=settings.openai_api_key, model="gpt-4o-mini", temperature=0)
    elif settings.anthropic_api_key:
        return ChatAnthropic(api_key=settings.anthropic_api_key, model="claude-3-sonnet-20240229", temperature=0)
    else:
        raise ValueError("No LLM API key configured. Please set OPENAI_API_KEY or ANTHROPIC_API_KEY.")

async def scanner_agent(target: str) -> Dict[str, Any]:
    """
    Scanner agent workflow:
    1. Run nuclei scan
    2. Analyze vulnerabilities with LLM
    3. Prioritize and report
    """
    
    async def scan_node(state: ScannerState):
        logger.info(f"Scanner agent scanning target: {state.target}")
        tool = NucleiTool()
        try:
            # Run nuclei with default cves templates
            results = await tool.execute(target=state.target, templates="cves")
            vulns = results.get("vulnerabilities", [])
            return {"scan_results": results, "vulnerabilities": vulns}
        except Exception as e:
            logger.error(f"Nuclei scan failed: {e}")
            return {"scan_results": {"error": str(e)}}

    async def analyze_node(state: ScannerState):
        logger.info("Scanner agent analyzing vulnerabilities...")
        if not state.vulnerabilities:
            return {"analysis": "No vulnerabilities found or scan failed.", "next_action": "done"}
            
        try:
            llm = get_llm()
            
            # Create a summary for the LLM
            vuln_list = []
            for v in state.vulnerabilities:
                vuln_list.append(f"- [{v.get('severity')}] {v.get('cve_id') or 'Unknown ID'}: {v.get('description')}")
            
            vuln_text = "\n".join(vuln_list[:50]) # Limit to 50 to avoid context window issues
            
            prompt = f"""
            You are a senior security engineer. Analyze these vulnerability scan results for {state.target}.
            
            Vulnerabilities found ({len(state.vulnerabilities)} total, showing top 50):
            {vuln_text}
            
            Tasks:
            1. Prioritize these findings based on severity and real-world exploitability.
            2. Identify false positives if any seem likely.
            3. Recommend specific remediation steps for the top 3 critical issues.
            
            Format your response as a structured report.
            """
            
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            return {"analysis": response.content}
        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            return {"analysis": f"Analysis failed: {str(e)}"}

    async def decide_node(state: ScannerState):
        return {"next_action": "done"}

    # Build graph
    workflow = StateGraph(ScannerState)
    workflow.add_node("scan", scan_node)
    workflow.add_node("analyze", analyze_node)
    workflow.add_node("decide", decide_node)
    
    workflow.add_edge("scan", "analyze")
    workflow.add_edge("analyze", "decide")
    
    workflow.add_conditional_edges(
        "decide",
        lambda x: x.next_action,
        {
            "done": END
        }
    )
    
    workflow.set_entry_point("scan")
    app = workflow.compile()
    
    final_state = await app.ainvoke({"target": target})
    return final_state
