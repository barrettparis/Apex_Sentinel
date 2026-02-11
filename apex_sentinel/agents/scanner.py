import logging
from typing import Optional, Dict, Any, List
from pydantic import BaseModel

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from apex_sentinel.core.config import settings
from apex_sentinel.tools.web.nuclei import NucleiTool
from apex_sentinel.tools.web.subfinder import SubfinderTool
from apex_sentinel.tools.web.httpx import HttpxTool

logger = logging.getLogger(__name__)

class ScannerState(BaseModel):
    target: str
    subdomains: List[str] = []
    live_urls: List[str] = []
    scan_results: Optional[Dict[str, Any]] = None
    vulnerabilities: List[Dict[str, Any]] = []
    analysis: Optional[str] = None
    next_action: Optional[str] = None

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

async def scanner_agent(target: str) -> Dict[str, Any]:
    """
    Scanner agent workflow:
    1. Subdomain Enumeration (Subfinder)
    2. Live Host Detection (HTTPX)
    3. Vulnerability Scan (Nuclei)
    4. Analysis (LLM)
    """
    
    async def recon_node(state: ScannerState):
        logger.info(f"Starting reconnaissance on {state.target}")
        
        # 1. Subdomain Enumeration
        subfinder = SubfinderTool()
        subdomains = await subfinder.run(domain=state.target)
        logger.info(f"Found {len(subdomains)} subdomains")
        
        # 2. Live Host Detection
        httpx = HttpxTool()
        live_urls = await httpx.run(targets=subdomains)
        logger.info(f"Found {len(live_urls)} live URLs")
        
        return {"subdomains": subdomains, "live_urls": live_urls}

    async def scan_node(state: ScannerState):
        logger.info(f"Scanner agent scanning {len(state.live_urls)} targets")
        tool = NucleiTool()
        all_vulns = []
        
        # Scan live URLs if available, otherwise fallback to target
        targets_to_scan = state.live_urls if state.live_urls else [state.target]
        
        # For large lists, we might want to batch this or pass list to nuclei file
        # For now, we'll scan the first 10 to avoid timeouts in this demo phase
        targets_to_scan = targets_to_scan[:10]
        
        for t in targets_to_scan:
            try:
                results = await tool.run(target=t, templates="cves")
                if results.get("vulnerabilities"):
                    all_vulns.extend(results["vulnerabilities"])
            except Exception as e:
                logger.error(f"Scan failed for {t}: {e}")

        return {"vulnerabilities": all_vulns}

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
            
            Format your response as a structured report, but keep the tone casual and friendly. Start with a casual greeting like "Yo! Here's the scoop.".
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
    workflow.add_node("recon", recon_node)
    workflow.add_node("scan", scan_node)
    workflow.add_node("analyze", analyze_node)
    workflow.add_node("decide", decide_node)
    
    workflow.add_edge("recon", "scan")
    workflow.add_edge("scan", "analyze")
    workflow.add_edge("analyze", "decide")
    
    workflow.add_conditional_edges(
        "decide",
        lambda x: x.next_action,
        {
            "done": END
        }
    )
    
    workflow.set_entry_point("recon")
    app = workflow.compile()
    
    final_state = await app.ainvoke({"target": target})
    return final_state
