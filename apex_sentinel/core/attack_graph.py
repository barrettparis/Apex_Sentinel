import networkx as nx
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class AttackGraph:
    def __init__(self):
        self.graph = nx.DiGraph()
        
    def build(self, target: str, scan_results: Dict[str, Any], vulnerabilities: List[Dict[str, Any]]):
        """Build attack graph from scan data"""
        self.graph.clear()
        
        # Root nodes
        self.graph.add_node("attacker", type="actor")
        self.graph.add_node(target, type="target")
        self.graph.add_edge("attacker", target, type="connects")
        
        # Add ports/services from Explorer results
        if scan_results and "ports" in scan_results:
            for port in scan_results["ports"]:
                port_node = f"{target}:{port['number']}"
                service_name = port.get('service', 'unknown')
                self.graph.add_node(port_node, type="service", service=service_name)
                self.graph.add_edge(target, port_node, type="hosts")
        
        # Add vulnerabilities from Scanner results
        for vuln in vulnerabilities:
            vuln_id = vuln.get("cve_id") or vuln.get("template_id") or "unknown"
            vuln_node = f"vuln:{vuln_id}"
            self.graph.add_node(vuln_node, type="vulnerability", severity=vuln.get("severity"))
            
            # Link to specific service if matched, otherwise to target
            # This is a simplification; real mapping would match ports
            self.graph.add_edge(target, vuln_node, type="has_vuln")
            
        logger.info(f"Attack graph built: {self.graph.number_of_nodes()} nodes, {self.graph.number_of_edges()} edges")
        
    def get_critical_paths(self) -> List[str]:
        """Identify critical vulnerability nodes"""
        critical_nodes = []
        for node, data in self.graph.nodes(data=True):
            if data.get("type") == "vulnerability":
                severity = data.get("severity", "").lower()
                if severity in ["critical", "high"]:
                    critical_nodes.append(node)
        return critical_nodes
