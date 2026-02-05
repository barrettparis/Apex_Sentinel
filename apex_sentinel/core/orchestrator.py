import logging
import os
from typing import Dict, Any, Optional
from apex_sentinel.agents.explorer import explorer_agent
from apex_sentinel.agents.scanner import scanner_agent
from apex_sentinel.agents.attacker import attacker_agent
from apex_sentinel.agents.remediator import remediator_agent
from apex_sentinel.agents.stealth import stealth_agent
from apex_sentinel.agents.quantum import quantum_agent
from apex_sentinel.core.config import settings
from apex_sentinel.core.attack_graph import AttackGraph
from apex_sentinel.sandbox.docker_manager import DockerSandboxManager
from apex_sentinel.sandbox.mirage_generator import MirageGenerator
from apex_sentinel.sandbox.external_manager import ExternalSandboxManager
from apex_sentinel.sandbox.live_attack_manager import LiveAttackManager, SecurityError
from apex_sentinel.core.adversarial_learning import AdversarialLearningSystem

logger = logging.getLogger(__name__)

class Orchestrator:
    """
    Orchestrates the execution of multiple agents for a complete mission.
    Supports multiple sandbox modes.
    """
    
    def __init__(self, sandbox_mode: Optional[str] = None):
        self.sandbox_mode = sandbox_mode or settings.sandbox_mode
        self.sandbox = None
        self.learning_system = None
        
        logger.info(f"Initializing Orchestrator with sandbox mode: {self.sandbox_mode}")
        
        if self.sandbox_mode == "docker":
            self.sandbox = DockerSandboxManager()
        elif self.sandbox_mode == "mirage":
            # Mirage uses DockerSandboxManager internally
            self.docker_manager = DockerSandboxManager()
            self.sandbox = MirageGenerator(self.docker_manager)
        elif self.sandbox_mode == "external":
            external_config = {
                "connection_type": settings.external_connection_type,
                "host": settings.external_host,
                "username": settings.external_username,
                "password": settings.external_password,
                "key_file": settings.external_key_file,
                "allowed_networks": settings.external_allowed_networks,
                "verification_marker": settings.external_verification_marker
            }
            self.sandbox = ExternalSandboxManager(external_config)
        elif self.sandbox_mode == "live":
            live_config = {
                "live_authorization_file": settings.live_authorization_file,
                "live_network_interface": settings.live_network_interface,
                "live_kill_switch_port": settings.live_kill_switch_port,
                "live_telemetry_endpoint": settings.live_telemetry_endpoint,
                "live_learning_api": settings.live_learning_api,
                "external_verification_marker": settings.external_verification_marker
            }
            self.sandbox = LiveAttackManager(live_config)
            
            # Initialize Adversarial Learning System if endpoints are configured
            if settings.live_telemetry_endpoint and settings.live_learning_api:
                self.learning_system = AdversarialLearningSystem(
                    telemetry_endpoint=settings.live_telemetry_endpoint,
                    learning_api=settings.live_learning_api
                )
                logger.info("Adversarial Learning System initialized")
                
            logger.warning("Live attack mode initialized. Requires verification before execution.")
        elif self.sandbox_mode == "none":
            self.sandbox = None
            logger.warning("Running without sandbox - exploitation disabled")
        elif self.sandbox_mode == "local":
             # Placeholder for local sandbox
             logger.warning("Local sandbox mode not fully implemented yet")
             self.sandbox = None
        else:
            raise ValueError(f"Invalid sandbox mode: {self.sandbox_mode}")

    async def run_mission(self, target: str) -> Dict[str, Any]:
        logger.info(f"Starting mission for target: {target}")
        mission_report = {"target": target, "mode": self.sandbox_mode}
        
        # Initialize Attack Graph
        attack_graph = AttackGraph()
        
        try:
            # --- SANDBOX SETUP ---
            if self.sandbox_mode == "docker":
                logger.info("Setting up Docker sandbox...")
                await self.sandbox.create_isolated_network()
                if target == "auto":
                    container = await self.sandbox.spawn_vulnerable_target()
                    target = container.attrs['NetworkSettings']['Networks'][self.sandbox.network_name]['IPAddress']
                    logger.info(f"Auto-spawned target at {target}")
                    mission_report["target"] = target

            elif self.sandbox_mode == "mirage":
                logger.info("Generating Mirage topology...")
                await self.sandbox.generate_topology()
                await self.sandbox.inject_traffic()
                if target == "auto":
                    if self.sandbox.active_services:
                        container = self.sandbox.active_services[0]
                        container.reload()
                        target = container.attrs['NetworkSettings']['Networks'][self.sandbox.sandbox.network_name]['IPAddress']
                        logger.info(f"Selected Mirage target: {target}")
                        mission_report["target"] = target

            elif self.sandbox_mode == "external":
                logger.info("Connecting to external sandbox...")
                await self.sandbox.connect()
                if not await self.sandbox.verify_sandbox():
                    raise SecurityError("External sandbox verification failed!")

            elif self.sandbox_mode == "live":
                logger.critical("Activating LIVE ATTACK mode...")
                if not await self.sandbox.verify_airgap():
                    raise SecurityError("Air-gap verification FAILED! Aborting.")
                if not await self.sandbox.verify_authorization():
                    raise SecurityError("Authorization verification FAILED! Aborting.")
                
                await self.sandbox.enable_unrestricted_mode()
                logger.critical("Acting as real adversary - no restrictions")
                pass 

            # --- AGENT EXECUTION ---
            
            # Phase 1: Explorer Agent (Recon & Port Scan)
            logger.info("Phase 1: Launching Explorer Agent")
            explorer_results = {}
            try:
                # Pass learning system if available (only in live mode)
                explorer_results = await explorer_agent(target, learning_system=self.learning_system)
                mission_report["explorer"] = explorer_results
            except Exception as e:
                logger.error(f"Explorer agent failed: {e}")
                mission_report["explorer"] = {"error": str(e)}
                
            # Phase 2: Scanner Agent (Web Vuln Scan)
            logger.info("Phase 2: Launching Scanner Agent")
            scanner_results = {}
            try:
                scanner_results = await scanner_agent(target)
                mission_report["scanner"] = scanner_results
            except Exception as e:
                logger.error(f"Scanner agent failed: {e}")
                mission_report["scanner"] = {"error": str(e)}

            # Phase 3: Attack Graph Generation
            logger.info("Phase 3: Building Attack Graph")
            try:
                scan_data = explorer_results.get("scan_results", {})
                vulns = scanner_results.get("vulnerabilities", [])
                
                attack_graph.build(target, scan_data, vulns)
                mission_report["attack_graph"] = {
                    "nodes": attack_graph.graph.number_of_nodes(),
                    "edges": attack_graph.graph.number_of_edges(),
                    "critical_paths": attack_graph.get_critical_paths()
                }
            except Exception as e:
                logger.error(f"Attack graph generation failed: {e}")

            # Phase 4: Attacker Agent (Exploitation)
            # Only run if in a safe sandbox mode
            safe_modes = ["docker", "mirage", "external", "live"]
            attacker_results = {}
            
            if self.sandbox_mode in safe_modes:
                logger.info(f"Phase 4: Launching Attacker Agent ({self.sandbox_mode} mode)")
                try:
                    vulns = scanner_results.get("vulnerabilities", [])
                    if vulns:
                        attacker_results = await attacker_agent(
                            target, 
                            vulns, 
                            learning_system=self.learning_system
                        )
                        mission_report["attacker"] = attacker_results
                    else:
                        logger.info("Skipping exploitation: No vulnerabilities found")
                        mission_report["attacker"] = {"status": "skipped", "reason": "no_vulns"}
                except Exception as e:
                    logger.error(f"Attacker agent failed: {e}")
                    mission_report["attacker"] = {"error": str(e)}
            else:
                logger.warning(f"Skipping exploitation: Not allowed in '{self.sandbox_mode}' mode")
                mission_report["attacker"] = {"status": "skipped", "reason": "unsafe_mode"}

            # Phase 4.5: Stealth Agent (Post-Exploitation)
            if self.sandbox_mode in safe_modes and attacker_results.get("success"):
                logger.info("Phase 4.5: Launching Stealth Agent")
                try:
                    # In a real scenario, we would retrieve the actual session ID from the exploit result
                    # For this demonstration, we assume session ID 1 if exploitation was successful
                    session_id = 1 
                    stealth_results = await stealth_agent(target, session_id=session_id)
                    mission_report["stealth"] = stealth_results
                except Exception as e:
                    logger.error(f"Stealth agent failed: {e}")
                    mission_report["stealth"] = {"error": str(e)}

            # Phase 5: Remediator Agent
            logger.info("Phase 5: Launching Remediator Agent")
            try:
                # Aggregate findings
                all_findings = []
                
                # From Scanner
                if "vulnerabilities" in scanner_results:
                    for v in scanner_results["vulnerabilities"]:
                        all_findings.append({
                            "type": "vulnerability",
                            "id": v.get("cve_id") or v.get("template_id"),
                            "severity": v.get("severity"),
                            "description": v.get("description") or v.get("name")
                        })
                
                # From Attacker
                if attacker_results.get("success"):
                    all_findings.append({
                        "type": "exploit",
                        "id": "confirmed_exploit",
                        "severity": "critical",
                        "description": f"Target confirmed exploitable via {attacker_results.get('exploit_plan', {}).get('module')}"
                    })
                
                if all_findings:
                    remediator_results = await remediator_agent(target, all_findings)
                    mission_report["remediator"] = remediator_results
                else:
                    logger.info("No findings to remediate")
                    mission_report["remediator"] = {"status": "skipped", "reason": "no_findings"}
                    
            except Exception as e:
                logger.error(f"Remediator agent failed: {e}")
                mission_report["remediator"] = {"error": str(e)}

            # Phase 6: Quantum Agent (Future Proofing)
            logger.info("Phase 6: Launching Quantum Agent")
            try:
                quantum_results = await quantum_agent(target)
                mission_report["quantum"] = quantum_results
            except Exception as e:
                logger.error(f"Quantum agent failed: {e}")
                mission_report["quantum"] = {"error": str(e)}
                
        except Exception as e:
            logger.error(f"Mission execution failed: {e}")
            mission_report["error"] = str(e)
        finally:
            # --- CLEANUP ---
            if self.sandbox_mode == "docker":
                await self.sandbox.cleanup()
            elif self.sandbox_mode == "mirage":
                await self.sandbox.sandbox.cleanup() 
            elif self.sandbox_mode == "external":
                await self.sandbox.disconnect()
            
        logger.info("Mission complete")
        return mission_report
