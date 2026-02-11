import logging
import os
import operator
import atexit
import signal
import json
from datetime import datetime
from typing import Dict, Any, Optional, List, Annotated, Union

from pydantic import BaseModel
from langgraph.graph import StateGraph, END
from langgraph.types import Send
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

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
from apex_sentinel.sandbox.live_attack_manager import (
    LiveAttackManager, SecurityError
)
from apex_sentinel.core.adversarial_learning import AdversarialLearningSystem
from apex_sentinel.core.human_approval import HumanApprovalNode
from apex_sentinel.core.swarm import AdversarialSwarm
from apex_sentinel.core.learning import ContinuousLearningSystem
from apex_sentinel.utils.profiling import profile_async
from apex_sentinel.utils.telemetry import (
    tracer, MISSION_COUNTER, AGENT_DURATION, VULN_FOUND
)

logger = logging.getLogger(__name__)


class MissionState(BaseModel):
    target: str
    sandbox_mode: str
    history: Annotated[List[str], operator.add] = []

    # Agent outputs
    scan_results: Optional[Dict[str, Any]] = None
    vulnerabilities: Annotated[List[Dict[str, Any]], operator.add] = []
    exploit_results: Optional[Dict[str, Any]] = None
    stealth_results: Optional[Dict[str, Any]] = None
    remediation_report: Optional[Dict[str, Any]] = None

    next_agent: str = "supervisor"


class MastermindOrchestrator:
    """
    Hierarchical multi-agent system using LangGraph supervisor
    """
    def __init__(
        self,
        sandbox_mode: str = "docker",
        learning_system: Optional[Any] = None
    ):
        self.sandbox_mode = sandbox_mode
        self.learning_system = learning_system

    def _get_llm(self) -> Union[ChatOpenAI, ChatAnthropic]:
        if settings.openai_api_key:
            return ChatOpenAI(
                api_key=settings.openai_api_key.get_secret_value(),
                model="gpt-4o-mini",
                temperature=0
            )
        elif settings.anthropic_api_key:
            return ChatAnthropic(
                api_key=settings.anthropic_api_key.get_secret_value(),
                model="claude-3-sonnet-20240229",
                temperature=0
            )
        else:
            raise ValueError("No LLM API key configured.")

    async def _supervisor_node(self, state: MissionState) -> Dict[str, Any]:
        logger.info("Supervisor deciding next agent...")
        llm = self._get_llm()

        prompt = f"""
        You are the Mission Supervisor for an autonomous penetration testing system.
        Target: {state.target}
        Sandbox Mode: {state.sandbox_mode}

        Current Mission Status:
        - Explorer (Recon): {"Done" if state.scan_results else "Pending"}
        - Scanner (Vuln): {"Done" if state.vulnerabilities else "Pending"}
        - Attacker (Exploit): {"Done" if state.exploit_results else "Pending"}
        - Stealth (Post-Exp): {"Done" if state.stealth_results else "Pending"}
        - Remediator (Report): {"Done" if state.remediation_report else "Pending"}

        History of actions: {state.history}

        Decide the next agent to activate.
        Rules:
        1. Explorer must run first.
        2. Scanner runs after Explorer.
        3. Attacker runs after Scanner IF vulnerabilities exist AND sandbox_mode is safe (docker, mirage, external, live).
        4. Stealth runs after Attacker IF exploitation was successful.
        5. Remediator runs last to generate report.
        6. If a step fails or is skipped, move to the next logical step or finish.
        7. If all necessary steps are complete, choose 'done'.

        Return ONLY the agent name: explorer, scanner, attacker, stealth, remediator, or done.
        """

        response = await llm.ainvoke([HumanMessage(content=prompt)])
        next_agent = response.content.strip().lower()

        # Fallback cleanup
        valid_agents = ["explorer", "scanner", "attacker", "stealth", "remediator", "done"]
        found = False
        for agent in valid_agents:
            if agent in next_agent:
                next_agent = agent
                found = True
                break
        if not found:
            next_agent = "done"

        logger.info(f"Supervisor selected: {next_agent}")
        return {"next_agent": next_agent}

    async def _explorer_wrapper(self, state: MissionState) -> Dict[str, Any]:
        logger.info("Running Explorer via Supervisor")
        res = await explorer_agent(
            state.target,
            learning_system=self.learning_system
        )
        return {
            "scan_results": res.get("scan_results"),
            "history": ["explorer_run"],
            "next_agent": "supervisor"
        }

    async def _web_scanner_wrapper(self, state: MissionState) -> Dict[str, Any]:
        logger.info("Running Web Scanner via Supervisor")
        res = await scanner_agent(state.target)
        return {
            "vulnerabilities": res.get("vulnerabilities", []),
            "history": ["web_scanner_run"],
            "next_agent": "supervisor"
        }

    async def _api_scanner_wrapper(self, state: MissionState) -> Dict[str, Any]:
        logger.info("Running API Scanner via Supervisor")
        # Simulating API scan using the same agent for now
        res = await scanner_agent(state.target)
        return {
            "vulnerabilities": res.get("vulnerabilities", []),
            "history": ["api_scanner_run"],
            "next_agent": "supervisor"
        }

    async def _attacker_wrapper(self, state: MissionState) -> Dict[str, Any]:
        logger.info("Running Attacker via Supervisor")
        safe_modes = ["docker", "mirage", "external", "live"]
        if state.sandbox_mode not in safe_modes:
            logger.warning("Skipping Attacker: Unsafe mode")
            return {
                "exploit_results": {"status": "skipped"},
                "history": ["attacker_skipped"],
                "next_agent": "supervisor"
            }

        # HUMAN APPROVAL CHECK
        approval = HumanApprovalNode()
        approved = await approval.request_approval(
            action="Execute Exploits",
            details={
                "Target": state.target,
                "Sandbox Mode": state.sandbox_mode,
                "Vulnerabilities": len(state.vulnerabilities)
            }
        )

        if not approved:
            return {
                "exploit_results": {
                    "status": "skipped",
                    "reason": "user_denied"
                },
                "history": ["attacker_denied"],
                "next_agent": "supervisor"
            }

        res = await attacker_agent(
            state.target,
            state.vulnerabilities,
            learning_system=self.learning_system
        )
        return {
            "exploit_results": res,
            "history": ["attacker_run"],
            "next_agent": "supervisor"
        }

    async def _stealth_wrapper(self, state: MissionState) -> Dict[str, Any]:
        logger.info("Running Stealth via Supervisor")

        # Check if exploitation was successful
        if state.exploit_results and state.exploit_results.get("success"):
            exploit_data = state.exploit_results.get("exploit_result", {})
            session_id = exploit_data.get("session_id")

            if session_id:
                logger.info(
                    f"Exploitation successful. Using Session ID: {session_id}"
                )
                try:
                    res = await stealth_agent(
                        state.target,
                        session_id=int(session_id)
                    )
                    return {
                        "stealth_results": res,
                        "history": ["stealth_run"],
                        "next_agent": "supervisor"
                    }
                except Exception as e:
                    logger.error(f"Stealth agent failed: {e}")
                    return {
                        "stealth_results": {
                            "status": "failed",
                            "error": str(e)
                        },
                        "history": ["stealth_failed"],
                        "next_agent": "supervisor"
                    }
            else:
                logger.warning(
                    "Exploitation marked success but no Session ID found."
                )
                return {
                    "stealth_results": {
                        "status": "skipped",
                        "reason": "missing_session_id"
                    },
                    "history": ["stealth_skipped"],
                    "next_agent": "supervisor"
                }
        else:
            return {
                "stealth_results": {
                    "status": "skipped",
                    "reason": "no_session"
                },
                "history": ["stealth_skipped"],
                "next_agent": "supervisor"
            }

    async def _remediator_wrapper(self, state: MissionState) -> Dict[str, Any]:
        logger.info("Running Remediator via Supervisor")
        # Aggregate findings
        findings = []
        for v in state.vulnerabilities:
            findings.append({
                "type": "vulnerability",
                "id": v.get("cve_id"),
                "severity": v.get("severity"),
                "description": v.get("description")
            })
        if state.exploit_results and state.exploit_results.get("success"):
            findings.append({
                "type": "exploit",
                "id": "confirmed_exploit",
                "severity": "critical",
                "description": "Exploitation successful"
            })

        res = await remediator_agent(state.target, findings)
        return {
            "remediation_report": res,
            "history": ["remediator_run"],
            "next_agent": "supervisor"
        }

    def _route_supervisor(self, state: MissionState) -> Union[str, List[Send]]:
        if state.next_agent == "scanner":
            return [
                Send("web_scanner", state),
                Send("api_scanner", state)
            ]
        return state.next_agent

    async def create_supervisor_graph(self) -> Any:
        """
        Create supervisor that decides which agent to invoke
        """
        # Build graph
        workflow = StateGraph(MissionState)
        workflow.add_node("supervisor", self._supervisor_node)
        workflow.add_node("explorer", self._explorer_wrapper)
        workflow.add_node("web_scanner", self._web_scanner_wrapper)
        workflow.add_node("api_scanner", self._api_scanner_wrapper)
        workflow.add_node("attacker", self._attacker_wrapper)
        workflow.add_node("stealth", self._stealth_wrapper)
        workflow.add_node("remediator", self._remediator_wrapper)

        # Supervisor routes to appropriate agent
        workflow.add_conditional_edges(
            "supervisor",
            self._route_supervisor,
            {
                "explorer": "explorer",
                "attacker": "attacker",
                "stealth": "stealth",
                "remediator": "remediator",
                "done": END
            }
        )

        # All agents return to supervisor
        for agent in [
            "explorer", "web_scanner", "api_scanner",
            "attacker", "stealth", "remediator"
        ]:
            workflow.add_edge(agent, "supervisor")

        workflow.set_entry_point("supervisor")
        return workflow.compile()


class Orchestrator:
    """
    Orchestrates the execution of multiple agents for a complete mission.
    Supports multiple sandbox modes.
    """

    def __init__(self, sandbox_mode: Optional[str] = None):
        self.sandbox_mode = sandbox_mode or settings.sandbox_mode
        self.sandbox: Any = None
        self.learning_system: Optional[Any] = None
        self.continuous_learning = ContinuousLearningSystem()
        self.current_report: Dict[str, Any] = {}

        # Autosave hooks
        atexit.register(self.save_mission_state)
        signal.signal(signal.SIGTERM, self._handle_exit)
        signal.signal(signal.SIGINT, self._handle_exit)

        self._init_sandbox_manager()

    def _handle_exit(self, signum, frame):
        logger.info(f"Received signal {signum}, autosaving...")
        self.save_mission_state()
        exit(1)

    def save_mission_state(self):
        """Saves the current mission state to a JSON file."""
        if not self.current_report:
            return
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"mission_autosave_{timestamp}.json"
        try:
            with open(filename, 'w') as f:
                json.dump(self.current_report, f, indent=2, default=str)
            logger.info(f"Mission state autosaved to {filename}")
        except Exception as e:
            logger.error(f"Failed to autosave mission state: {e}")

    def _init_sandbox_manager(self):
        logger.info(f"Initializing Orchestrator with sandbox mode: {self.sandbox_mode}")
        if self.sandbox_mode == "docker":
            self.sandbox = DockerSandboxManager()
        elif self.sandbox_mode == "mirage":
            self.docker_manager = DockerSandboxManager()
            self.sandbox = MirageGenerator(self.docker_manager)
        elif self.sandbox_mode == "external":
            self._init_external_sandbox()
        elif self.sandbox_mode == "live":
            self._init_live_sandbox()
        elif self.sandbox_mode == "none":
            self.sandbox = None
            logger.warning("Running without sandbox - exploitation disabled")
        elif self.sandbox_mode == "local":
            logger.warning("Local sandbox mode not fully implemented yet")
            self.sandbox = None
        else:
            raise ValueError(f"Invalid sandbox mode: {self.sandbox_mode}")

    def _init_external_sandbox(self):
        external_config = {
            "connection_type": settings.external_connection_type,
            "host": settings.external_host,
            "username": settings.external_username,
            "password": (
                settings.external_password.get_secret_value()
                if settings.external_password else None
            ),
            "key_file": settings.external_key_file,
            "allowed_networks": settings.external_allowed_networks,
            "verification_marker": settings.external_verification_marker
        }
        self.sandbox = ExternalSandboxManager(external_config)

    def _init_live_sandbox(self):
        live_config = {
            "live_authorization_file": settings.live_authorization_file,
            "live_network_interface": settings.live_network_interface,
            "live_kill_switch_port": settings.live_kill_switch_port,
            "live_telemetry_endpoint": settings.live_telemetry_endpoint,
            "live_learning_api": settings.live_learning_api,
            "external_verification_marker": settings.external_verification_marker
        }
        self.sandbox = LiveAttackManager(live_config)
        if settings.live_telemetry_endpoint and settings.live_learning_api:
            self.learning_system = AdversarialLearningSystem(
                telemetry_endpoint=settings.live_telemetry_endpoint,
                learning_api=settings.live_learning_api
            )
            logger.info("Adversarial Learning System initialized")
        logger.warning("Live attack mode initialized.")

    async def _setup_sandbox(self, target: str) -> str:
        """Sets up the sandbox environment and returns the effective target IP."""
        if self.sandbox_mode == "docker" and self.sandbox:
            logger.info("Setting up Docker sandbox...")
            await self.sandbox.create_isolated_network()
            if target == "auto":
                container = await self.sandbox.spawn_vulnerable_target()
                target = container.attrs['NetworkSettings']['Networks'][
                    self.sandbox.network_name
                ]['IPAddress']
                logger.info(f"Auto-spawned target at {target}")

        elif self.sandbox_mode == "mirage" and self.sandbox:
            logger.info("Generating Mirage topology...")
            await self.sandbox.generate_topology()
            await self.sandbox.inject_traffic()
            if target == "auto":
                if self.sandbox.active_services:
                    container = self.sandbox.active_services[0]
                    container.reload()
                    target = container.attrs['NetworkSettings']['Networks'][
                        self.sandbox.sandbox.network_name
                    ]['IPAddress']
                    logger.info(f"Selected Mirage target: {target}")

        elif self.sandbox_mode == "external" and self.sandbox:
            logger.info("Connecting to external sandbox...")
            await self.sandbox.connect()
            if not await self.sandbox.verify_sandbox():
                raise SecurityError("External sandbox verification failed!")

        elif self.sandbox_mode == "live" and self.sandbox:
            logger.critical("Activating LIVE ATTACK mode...")
            if not await self.sandbox.verify_authorization():
                raise SecurityError("Authorization verification FAILED! Aborting.")
            await self.sandbox.enable_unrestricted_mode()
            logger.critical("Acting as real adversary - no restrictions")

        return target

    async def _run_explorer(self, target: str) -> Dict[str, Any]:
        logger.info("Phase 1: Launching Explorer Agent")
        with tracer.start_as_current_span("explorer_agent"):
            with AGENT_DURATION.labels(agent_name="explorer").time():
                try:
                    return await explorer_agent(
                        target,
                        learning_system=self.learning_system
                    )
                except Exception as e:
                    logger.error(f"Explorer agent failed: {e}")
                    return {"error": str(e)}

    async def _run_scanner(self, target: str) -> Dict[str, Any]:
        logger.info("Phase 2: Launching Scanner Agent")
        with tracer.start_as_current_span("scanner_agent"):
            with AGENT_DURATION.labels(agent_name="scanner").time():
                try:
                    results = await scanner_agent(target)
                    if results and "vulnerabilities" in results:
                        for v in results["vulnerabilities"]:
                            VULN_FOUND.labels(
                                severity=v.get("severity", "unknown")
                            ).inc()
                    return results
                except Exception as e:
                    logger.error(f"Scanner agent failed: {e}")
                    return {"error": str(e)}

    async def _run_attacker(
        self,
        target: str,
        vulns: List[Dict[str, Any]],
        use_swarm: bool
    ) -> Dict[str, Any]:
        safe_modes = ["docker", "mirage", "external", "live"]
        if self.sandbox_mode not in safe_modes:
            logger.warning(f"Skipping exploitation: Not allowed in '{self.sandbox_mode}' mode")
            return {"status": "skipped", "reason": "unsafe_mode"}

        logger.info(f"Phase 4: Launching Attacker Agent ({self.sandbox_mode} mode)")
        
        approval = HumanApprovalNode()
        approved = await approval.request_approval(
            action="Execute Exploits",
            details={
                "Target": target,
                "Sandbox Mode": self.sandbox_mode,
                "Vulnerabilities": len(vulns)
            }
        )

        if not approved:
            logger.warning("Exploitation denied by user.")
            return {"status": "skipped", "reason": "user_denied"}

        if not vulns:
            logger.info("Skipping exploitation: No vulnerabilities found")
            return {"status": "skipped", "reason": "no_vulns"}

        with tracer.start_as_current_span("attacker_agent"):
            with AGENT_DURATION.labels(agent_name="attacker").time():
                try:
                    if use_swarm:
                        return await self._run_swarm_attacker(target, vulns)
                    else:
                        # Calls the Script Generator Agent
                        return await attacker_agent(
                            target,
                            vulns,
                            learning_system=self.learning_system
                        )
                except Exception as e:
                    logger.error(f"Attacker agent failed: {e}")
                    return {"error": str(e)}

    async def _run_swarm_attacker(self, target: str, vulns: List[Dict[str, Any]]) -> Dict[str, Any]:
        logger.info("Activating Adversarial Swarm...")
        swarm = AdversarialSwarm(target, vulns)
        swarm_results = await swarm.spawn_swarm(count=3)
        
        # We return the swarm results, but also need to format a standard attacker result
        # for downstream agents. We'll attach swarm_results to the return dict.
        if swarm_results["success"]:
            best_details = swarm_results["best_agent"]["details"]
            best_details["success"] = True
            best_details["swarm_data"] = swarm_results
            return best_details
        else:
            return {
                "success": False,
                "status": "failed",
                "swarm_data": swarm_results
            }

    async def _run_stealth(self, target: str, attacker_results: Dict[str, Any]) -> Dict[str, Any]:
        safe_modes = ["docker", "mirage", "external", "live"]
        if self.sandbox_mode not in safe_modes or not attacker_results.get("success"):
            return {"status": "skipped", "reason": "no_session_or_unsafe"}

        logger.info("Phase 4.5: Launching Stealth Agent")
        with tracer.start_as_current_span("stealth_agent"):
            with AGENT_DURATION.labels(agent_name="stealth").time():
                try:
                    exploit_data = attacker_results.get("exploit_result", {})
                    session_id = exploit_data.get("session_id")

                    if session_id:
                        logger.info(f"Using Session ID: {session_id}")
                        return await stealth_agent(target, session_id=int(session_id))
                    else:
                        logger.warning("Exploitation successful but no session ID returned")
                        return {"status": "skipped", "reason": "missing_session_id"}
                except Exception as e:
                    logger.error(f"Stealth agent failed: {e}")
                    return {"error": str(e)}

    async def _run_remediator(
        self,
        target: str,
        scanner_results: Dict[str, Any],
        attacker_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        logger.info("Phase 5: Launching Remediator Agent")
        with tracer.start_as_current_span("remediator_agent"):
            with AGENT_DURATION.labels(agent_name="remediator").time():
                try:
                    all_findings = []
                    if "vulnerabilities" in scanner_results:
                        for v in scanner_results["vulnerabilities"]:
                            all_findings.append({
                                "type": "vulnerability",
                                "id": v.get("cve_id") or v.get("template_id"),
                                "severity": v.get("severity"),
                                "description": v.get("description") or v.get("name")
                            })

                    if attacker_results.get("success"):
                        all_findings.append({
                            "type": "exploit",
                            "id": "confirmed_exploit",
                            "severity": "critical",
                            "description": (
                                f"Target confirmed exploitable via "
                                f"{attacker_results.get('exploit_plan', {}).get('module')}"
                            )
                        })

                    if all_findings:
                        return await remediator_agent(target, all_findings)
                    else:
                        logger.info("No findings to remediate")
                        return {"status": "skipped", "reason": "no_findings"}
                except Exception as e:
                    logger.error(f"Remediator agent failed: {e}")
                    return {"error": str(e)}

    async def _run_quantum(self, target: str) -> Dict[str, Any]:
        logger.info("Phase 6: Launching Quantum Agent")
        with tracer.start_as_current_span("quantum_agent"):
            with AGENT_DURATION.labels(agent_name="quantum").time():
                try:
                    return await quantum_agent(target)
                except Exception as e:
                    logger.error(f"Quantum agent failed: {e}")
                    return {"error": str(e)}

    async def _cleanup_sandbox(self):
        logger.info("Initiating resource cleanup...")
        try:
            if self.sandbox_mode == "docker" and self.sandbox:
                await self.sandbox.cleanup()
            elif self.sandbox_mode == "mirage" and self.sandbox:
                await self.sandbox.sandbox.cleanup()
            elif self.sandbox_mode == "external" and self.sandbox:
                await self.sandbox.disconnect()
        except Exception as cleanup_error:
            logger.error(f"Cleanup failed: {cleanup_error}")

    @profile_async
    async def run_mission(
        self,
        target: str,
        use_swarm: bool = False
    ) -> Dict[str, Any]:
        with tracer.start_as_current_span("run_mission") as span:
            span.set_attribute("target", target)
            span.set_attribute("mode", self.sandbox_mode)

            logger.info(f"Starting mission for target: {target} (Swarm: {use_swarm})")
            # Initialize report in self.current_report for autosave
            self.current_report = {
                "target": target,
                "mode": self.sandbox_mode,
                "start_time": datetime.now().isoformat(),
                "status": "running"
            }

            try:
                # Setup
                target = await self._setup_sandbox(target)
                self.current_report["target_ip"] = target

                # Phase 1: Explorer
                explorer_results = await self._run_explorer(target)
                self.current_report["explorer"] = explorer_results

                # Phase 2: Scanner
                scanner_results = await self._run_scanner(target)
                self.current_report["scanner"] = scanner_results

                # Phase 3: Attack Graph
                try:
                    attack_graph = AttackGraph()
                    scan_data = explorer_results.get("scan_results", {})
                    vulns = scanner_results.get("vulnerabilities", [])
                    attack_graph.build(target, scan_data, vulns)
                    self.current_report["attack_graph"] = {
                        "nodes": attack_graph.graph.number_of_nodes(),
                        "edges": attack_graph.graph.number_of_edges(),
                        "critical_paths": attack_graph.get_critical_paths()
                    }
                except Exception as e:
                    logger.error(f"Attack graph generation failed: {e}")

                # Phase 4: Attacker
                vulns = scanner_results.get("vulnerabilities", [])
                attacker_results = await self._run_attacker(target, vulns, use_swarm)
                self.current_report["attacker"] = attacker_results
                if "swarm_data" in attacker_results:
                    self.current_report["swarm"] = attacker_results.pop("swarm_data")

                # Phase 4.5: Stealth
                stealth_results = await self._run_stealth(target, attacker_results)
                self.current_report["stealth"] = stealth_results

                # Phase 5: Remediator
                remediator_results = await self._run_remediator(target, scanner_results, attacker_results)
                self.current_report["remediator"] = remediator_results

                # Phase 6: Quantum
                quantum_results = await self._run_quantum(target)
                self.current_report["quantum"] = quantum_results

                MISSION_COUNTER.labels(status="success").inc()
                self.current_report["status"] = "completed"

            except Exception as e:
                span.record_exception(e)
                MISSION_COUNTER.labels(status="failed").inc()
                logger.critical(f"Critical Mission Failure: {e}", exc_info=True)
                self.current_report["error"] = str(e)
                self.current_report["status"] = "failed"
            finally:
                self.current_report["end_time"] = datetime.now().isoformat()
                await self._cleanup_sandbox()

            # Continuous Learning
            try:
                self.continuous_learning.train_on_mission(self.current_report)
            except Exception as e:
                logger.error(f"Continuous learning update failed: {e}")

            logger.info("Mission complete")
            return self.current_report
