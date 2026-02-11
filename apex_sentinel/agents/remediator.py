import logging
import json
from typing import Optional, Dict, Any, List
from pydantic import BaseModel

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from apex_sentinel.core.config import settings

logger = logging.getLogger(__name__)

class RemediatorState(BaseModel):
    target: str
    findings: List[Dict[str, Any]] = []
    prioritized_risks: List[Dict[str, Any]] = []
    remediation_plan: List[Dict[str, Any]] = []
    executive_report: Optional[str] = None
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

async def remediator_agent(target: str, findings: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Remediator agent workflow:
    1. Analyze and prioritize findings
    2. Generate remediation steps
    3. Create executive report
    """
    
    async def prioritize_node(state: RemediatorState):
        logger.info("Prioritizing findings...")
        if not state.findings:
            return {"next_action": "done", "executive_report": "No findings to remediate."}
            
        llm = get_llm()
        
        # Prepare findings summary
        findings_text = json.dumps(state.findings[:20], indent=2) # Limit to top 20
        
        prompt = f"""
        You are a security consultant. Analyze these security findings for {state.target}:
        
        {findings_text}
        
        Prioritize them by risk (Critical, High, Medium, Low).
        Return a JSON list of objects with:
        - "id": finding identifier
        - "risk_level": level
        - "justification": short reason
        """
        
        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            content = response.content.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
                
            prioritized = json.loads(content)
            return {
                "prioritized_risks": prioritized,
                "next_action": "plan_remediation"
            }
        except Exception as e:
            logger.error(f"Prioritization failed: {e}")
            return {"next_action": "done", "executive_report": f"Error during prioritization: {str(e)}"}

    async def plan_remediation_node(state: RemediatorState):
        logger.info("Generating remediation plan...")
        llm = get_llm()
        
        risks_text = json.dumps(state.prioritized_risks, indent=2)
        
        prompt = f"""
        For the following prioritized risks on {state.target}:
        
        {risks_text}
        
        Generate specific technical remediation steps for the top 5 risks.
        Include code snippets or commands where applicable.
        Return a JSON list of objects with:
        - "risk_id": id from input
        - "title": remediation title
        - "steps": list of steps
        - "code_snippet": optional code/command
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
                "remediation_plan": plan,
                "next_action": "generate_report"
            }
        except Exception as e:
            logger.error(f"Remediation planning failed: {e}")
            return {"next_action": "done"}

    async def generate_report_node(state: RemediatorState):
        logger.info("Generating executive report...")
        llm = get_llm()
        
        prompt = f"""
        Generate a professional Executive Summary for a Penetration Test Report on {state.target}.
        
        Based on:
        - {len(state.findings)} total findings
        - Top risks: {json.dumps(state.prioritized_risks[:3])}
        - Key remediations: {json.dumps(state.remediation_plan[:3])}
        
        The report should be in Markdown format.
        Include:
        1. Executive Summary
        2. Risk Overview
        3. Key Recommendations
        4. Strategic Roadmap
        """
        
        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            return {
                "executive_report": response.content,
                "next_action": "done"
            }
        except Exception as e:
            return {"executive_report": f"Failed to generate report: {str(e)}", "next_action": "done"}

    # Build graph
    workflow = StateGraph(RemediatorState)
    workflow.add_node("prioritize", prioritize_node)
    workflow.add_node("plan", plan_remediation_node)
    workflow.add_node("report", generate_report_node)
    
    def router(state):
        return state.next_action

    workflow.add_conditional_edges(
        "prioritize",
        router,
        {"plan_remediation": "plan", "done": END}
    )
    workflow.add_conditional_edges(
        "plan",
        router,
        {"generate_report": "report", "done": END}
    )
    workflow.add_edge("report", END)
    
    workflow.set_entry_point("prioritize")
    app = workflow.compile()
    
    final_state = await app.ainvoke({
        "target": target, 
        "findings": findings
    })
    return final_state
