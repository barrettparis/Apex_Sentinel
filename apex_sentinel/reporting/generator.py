import logging
import json
import os
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from apex_sentinel.core.config import settings

logger = logging.getLogger(__name__)

class ReportGenerator:
    def __init__(self):
        self.template_dir = Path(__file__).parent / "templates"
        self.template_dir.mkdir(parents=True, exist_ok=True)
        self._create_default_templates()
        
        self.env = Environment(
            loader=FileSystemLoader(self.template_dir),
            autoescape=select_autoescape(['html', 'xml'])
        )

    def _get_llm(self):
        if settings.openai_api_key:
            return ChatOpenAI(api_key=settings.openai_api_key, model="gpt-4o-mini", temperature=0)
        elif settings.anthropic_api_key:
            return ChatAnthropic(api_key=settings.anthropic_api_key, model="claude-3-sonnet-20240229", temperature=0)
        return None

    def _create_default_templates(self):
        """Create default Jinja2 templates if they don't exist"""
        html_template = """
<!DOCTYPE html>
<html>
<head>
    <title>Apex Sentinel Report - {{ target }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 40px; line-height: 1.6; }
        h1, h2, h3 { color: #2c3e50; }
        .section { margin-bottom: 30px; border: 1px solid #ddd; padding: 20px; border-radius: 5px; }
        .critical { color: #e74c3c; font-weight: bold; }
        .high { color: #e67e22; font-weight: bold; }
        .medium { color: #f1c40f; font-weight: bold; }
        .low { color: #2ecc71; font-weight: bold; }
        table { width: 100%; border-collapse: collapse; }
        th, td { padding: 12px; border-bottom: 1px solid #ddd; text-align: left; }
        th { background-color: #f8f9fa; }
    </style>
</head>
<body>
    <h1>Apex Sentinel Mission Report</h1>
    <div class="section">
        <h2>Mission Overview</h2>
        <p><strong>Target:</strong> {{ target }}</p>
        <p><strong>Date:</strong> {{ timestamp }}</p>
        <p><strong>Mode:</strong> {{ mode }}</p>
    </div>

    {% if executive_summary %}
    <div class="section">
        <h2>Executive Summary</h2>
        <div style="white-space: pre-wrap;">{{ executive_summary }}</div>
    </div>
    {% endif %}

    {% if vulnerabilities %}
    <div class="section">
        <h2>Vulnerabilities Identified</h2>
        <table>
            <tr>
                <th>Severity</th>
                <th>ID</th>
                <th>Description</th>
            </tr>
            {% for vuln in vulnerabilities %}
            <tr>
                <td class="{{ vuln.severity|lower }}">{{ vuln.severity }}</td>
                <td>{{ vuln.id }}</td>
                <td>{{ vuln.description }}</td>
            </tr>
            {% endfor %}
        </table>
    </div>
    {% endif %}

    {% if attack_graph %}
    <div class="section">
        <h2>Attack Graph Analysis</h2>
        <p>Nodes: {{ attack_graph.nodes }}</p>
        <p>Edges: {{ attack_graph.edges }}</p>
        <p>Critical Paths: {{ attack_graph.critical_paths|length }}</p>
    </div>
    {% endif %}
    
    {% if exploit_results %}
    <div class="section">
        <h2>Exploitation Results</h2>
        <p><strong>Status:</strong> {{ exploit_results.status }}</p>
        {% if exploit_results.success %}
        <p class="critical">SUCCESSFUL EXPLOITATION CONFIRMED</p>
        <p>Module: {{ exploit_results.module }}</p>
        {% endif %}
    </div>
    {% endif %}

    {% if remediation %}
    <div class="section">
        <h2>Remediation Plan</h2>
        {% for item in remediation %}
        <h3>{{ item.title }}</h3>
        <ul>
            {% for step in item.steps %}
            <li>{{ step }}</li>
            {% endfor %}
        </ul>
        {% endfor %}
    </div>
    {% endif %}
</body>
</html>
        """
        
        template_path = self.template_dir / "report.html"
        if not template_path.exists():
            with open(template_path, "w") as f:
                f.write(html_template)

    async def generate_executive_summary(self, results: Dict[str, Any]) -> str:
        """High-level summary for executives using LLM"""
        llm = self._get_llm()
        if not llm:
            return "LLM not configured for summary generation."

        # Extract key metrics
        target = results.get("target", "Unknown")
        vulns = results.get("scanner", {}).get("vulnerabilities", [])
        critical_count = sum(1 for v in vulns if v.get("severity", "").lower() == "critical")
        high_count = sum(1 for v in vulns if v.get("severity", "").lower() == "high")
        exploited = results.get("attacker", {}).get("success", False)
        
        prompt = f"""
        Generate a concise Executive Summary for a penetration test on {target}.
        
        Key Metrics:
        - Critical Vulnerabilities: {critical_count}
        - High Vulnerabilities: {high_count}
        - Exploitation Successful: {exploited}
        
        The summary should be suitable for C-level executives. 
        Focus on business risk and overall security posture.
        """
        
        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            return response.content
        except Exception as e:
            logger.error(f"Failed to generate executive summary: {e}")
            return "Error generating summary."

    async def generate_technical_report(self, results: Dict[str, Any]) -> str:
        """Detailed technical report in Markdown"""
        target = results.get("target", "Unknown")
        timestamp = datetime.now().isoformat()
        
        report = [
            f"# Technical Security Assessment: {target}",
            f"**Date:** {timestamp}",
            f"**Mode:** {results.get('mode', 'unknown')}",
            "\n## 1. Network Reconnaissance",
        ]
        
        # Explorer Results
        exp = results.get("explorer", {})
        if "scan_results" in exp:
            ports = exp["scan_results"].get("ports", [])
            report.append(f"Open Ports: {len(ports)}")
            for p in ports:
                report.append(f"- {p['number']}/{p['state']} ({p['service']})")
        
        # Scanner Results
        report.append("\n## 2. Vulnerability Analysis")
        scan = results.get("scanner", {})
        vulns = scan.get("vulnerabilities", [])
        if vulns:
            for v in vulns:
                report.append(f"### [{v.get('severity')}] {v.get('cve_id') or 'ID'}")
                report.append(f"**Description:** {v.get('description')}")
                report.append(f"**Affected:** {v.get('affected_service') or 'Unknown'}")
                report.append("")
        else:
            report.append("No significant vulnerabilities identified.")
            
        # Exploitation
        report.append("\n## 3. Exploitation Phase")
        att = results.get("attacker", {})
        if att.get("status") == "skipped":
            report.append(f"Exploitation skipped: {att.get('reason')}")
        elif att.get("success"):
            report.append("**CRITICAL: Exploitation Successful**")
            report.append(f"Module: {att.get('exploit_plan', {}).get('module')}")
        else:
            report.append("Exploitation attempted but failed.")
            
        return "\n".join(report)

    async def generate_html_report(self, results: Dict[str, Any]) -> str:
        """Interactive HTML report using Jinja2"""
        template = self.env.get_template("report.html")
        
        # Prepare data for template
        vulns = []
        raw_vulns = results.get("scanner", {}).get("vulnerabilities", [])
        for v in raw_vulns:
            vulns.append({
                "severity": v.get("severity", "Unknown"),
                "id": v.get("cve_id") or v.get("template_id"),
                "description": v.get("description")
            })
            
        remediation = results.get("remediator", {}).get("remediation_plan", [])
        
        # Generate executive summary if not present
        exec_summary = results.get("remediator", {}).get("executive_report")
        if not exec_summary:
            exec_summary = await self.generate_executive_summary(results)

        html_content = template.render(
            target=results.get("target"),
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            mode=results.get("mode"),
            executive_summary=exec_summary,
            vulnerabilities=vulns,
            attack_graph=results.get("attack_graph"),
            exploit_results=results.get("attacker"),
            remediation=remediation
        )
        return html_content

    async def generate_json_export(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Machine-readable export"""
        # Add metadata
        export_data = results.copy()
        export_data["metadata"] = {
            "generated_at": datetime.now().isoformat(),
            "tool": "Apex Sentinel",
            "version": "0.1.0"
        }
        return export_data

    async def generate_stix_bundle(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """STIX 2.1 threat intelligence format (Simplified)"""
        # In a real implementation, use the stix2 library
        # Here we construct a basic JSON structure following STIX concepts
        
        target = results.get("target")
        timestamp = datetime.now().isoformat() + "Z"
        
        objects = [
            {
                "type": "identity",
                "id": "identity--apex-sentinel",
                "name": "Apex Sentinel",
                "identity_class": "system"
            },
            {
                "type": "report",
                "id": f"report--{hash(timestamp)}",
                "name": f"Security Assessment: {target}",
                "published": timestamp,
                "object_refs": [] # Would link to observed-data, vulnerability, etc.
            }
        ]
        
        # Add vulnerabilities
        vulns = results.get("scanner", {}).get("vulnerabilities", [])
        for i, v in enumerate(vulns):
            vuln_obj = {
                "type": "vulnerability",
                "id": f"vulnerability--{hash(v.get('cve_id', str(i)))}",
                "name": v.get("cve_id") or "Unknown Vulnerability",
                "description": v.get("description")
            }
            objects.append(vuln_obj)
            
        return {
            "type": "bundle",
            "id": f"bundle--{hash(timestamp)}",
            "objects": objects
        }
