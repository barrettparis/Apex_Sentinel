import logging
import os
import operator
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

    async def create_supervisor_graph(self) -> Any:
        """
        Create supervisor that decides which agent to invoke
        """

        async def supervisor_node(state: MissionState) -> Dict[str, Any]:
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
            if "done" in next_agent:
                next_agent = "done"
            elif "explorer" in next_agent:
                next_agent = "explorer"
            elif "scanner" in next_agent:
                next_agent = "scanner"
            elif "attacker" in next_agent:
                next_agent = "attacker"
            elif "stealth" in next_agent:
                next_agent = "stealth"
            elif "remediator" in next_agent:
                next_agent = "remediator"

            logger.info(f"Supervisor selected: {next_agent}")
            return {"next_agent": next_agent}

        async def explorer_wrapper(state: MissionState) -> Dict[str, Any]:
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

        async def web_scanner_wrapper(state: MissionState) -> Dict[str, Any]:
            logger.info("Running Web Scanner via Supervisor")
            res = await scanner_agent(state.target)
            return {
                "vulnerabilities": res.get("vulnerabilities", []),
                "history": ["web_scanner_run"],
                "next_agent": "supervisor"
            }

        async def api_scanner_wrapper(state: MissionState) -> Dict[str, Any]:
            logger.info("Running API Scanner via Supervisor")
            # Simulating API scan using the same agent for now
            res = await scanner_agent(state.target)
            return {
                "vulnerabilities": res.get("vulnerabilities", []),
                "history": ["api_scanner_run"],
                "next_agent": "supervisor"
            }

        async def attacker_wrapper(state: MissionState) -> Dict[str, Any]:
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

        async def stealth_wrapper(state: MissionState) -> Dict[str, Any]:
            logger.info("Running Stealth via Supervisor")

            # Check if exploitation was successful
            if state.exploit_results and state.exploit_results.get("success"):
                # Extract session ID from exploit results
                # Structure: exploit_results -> exploit_result -> session_id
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

        async def remediator_wrapper(state: MissionState) -> Dict[str, Any]:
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

        def route_supervisor(state: MissionState) -> Union[str, List[Send]]:
            if state.next_agent == "scanner":
                return [
                    Send("web_scanner", state),
                    Send("api_scanner", state)
                ]
            return state.next_agent

        # Build graph
        workflow = StateGraph(MissionState)
        workflow.add_node("supervisor", supervisor_node)
        workflow.add_node("explorer", explorer_wrapper)
        workflow.add_node("web_scanner", web_scanner_wrapper)
        workflow.add_node("api_scanner", api_scanner_wrapper)
        workflow.add_node("attacker", attacker_wrapper)
        workflow.add_node("stealth", stealth_wrapper)
        workflow.add_node("remediator", remediator_wrapper)

        # Supervisor routes to appropriate agent
        workflow.add_conditional_edges(
            "supervisor",
            route_supervisor,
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

        # Initialize Continuous Learning
        self.continuous_learning = ContinuousLearningSystem()

        logger.info(
            f"Initializing Orchestrator with sandbox mode: {self.sandbox_mode}"
        )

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
                "password": (
                    settings.external_password.get_secret_value()
                    if settings.external_password else None
                ),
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
                "external_verification_marker": (
                    settings.external_verification_marker
                )
            }
            self.sandbox = LiveAttackManager(live_config)

            # Initialize Adversarial Learning System if endpoints are configured
            if (
                settings.live_telemetry_endpoint and
                settings.live_learning_api
            ):
                self.learning_system = AdversarialLearningSystem(
                    telemetry_endpoint=settings.live_telemetry_endpoint,
                    learning_api=settings.live_learning_api
                )
                logger.info("Adversarial Learning System initialized")

            logger.warning(
                "Live attack mode initialized. Requires verification."
            )
        elif self.sandbox_mode == "none":
            self.sandbox = None
            logger.warning("Running without sandbox - exploitation disabled")
        elif self.sandbox_mode == "local":
            # Placeholder for local sandbox
            logger.warning("Local sandbox mode not fully implemented yet")
            self.sandbox = None
        else:
            raise ValueError(f"Invalid sandbox mode: {self.sandbox_mode}")

    @profile_async
    async def run_mission(
        self,
        target: str,
        use_swarm: bool = False
    ) -> Dict[str, Any]:
        with tracer.start_as_current_span("run_mission") as span:
            span.set_attribute("target", target)
            span.set_attribute("mode", self.sandbox_mode)

            logger.info(
                f"Starting mission for target: {target} (Swarm: {use_swarm})"
            )
            mission_report: Dict[str, Any] = {
                "target": target,
                "mode": self.sandbox_mode
            }

            # Initialize Attack Graph
            attack_graph = AttackGraph()

            try:
                # --- SANDBOX SETUP ---
                if self.sandbox_mode == "docker" and self.sandbox:
                    logger.info("Setting up Docker sandbox...")
                    await self.sandbox.create_isolated_network()
                    if target == "auto":
                        container = await self.sandbox.spawn_vulnerable_target()
                        target = container.attrs['NetworkSettings']['Networks'][
                            self.sandbox.network_name
                        ]['IPAddress']
                        logger.info(f"Auto-spawned target at {target}")
                        mission_report["target"] = target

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
                            mission_report["target"] = target

                elif self.sandbox_mode == "external" and self.sandbox:
                    logger.info("Connecting to external sandbox...")
                    await self.sandbox.connect()
                    if not await self.sandbox.verify_sandbox():
                        raise SecurityError(
                            "External sandbox verification failed!"
                        )

                elif self.sandbox_mode == "live" and self.sandbox:
                    logger.critical("Activating LIVE ATTACK mode...")
                    if not await self.sandbox.verify_airgap():
                        raise SecurityError(
                            "Air-gap verification FAILED! Aborting."
                        )
                    if not await self.sandbox.verify_authorization():
                        raise SecurityError(
                            "Authorization verification FAILED! Aborting."
                        )

                    await self.sandbox.enable_unrestricted_mode()
                    logger.critical("Acting as real adversary - no restrictions")

                # --- AGENT EXECUTION ---

                # Phase 1: Explorer Agent (Recon & Port Scan)
                logger.info("Phase 1: Launching Explorer Agent")
                explorer_results: Dict[str, Any] = {}
                with tracer.start_as_current_span("explorer_agent"):
                    with AGENT_DURATION.labels(agent_name="explorer").time():
                        try:
                            # Pass learning system if available
                            explorer_results = await explorer_agent(
                                target,
                                learning_system=self.learning_system
                            )
                            mission_report["explorer"] = explorer_results
                        except Exception as e:
                            logger.error(f"Explorer agent failed: {e}")
                            mission_report["explorer"] = {"error": str(e)}

                # Graceful degradation
                if "error" in explorer_results:
                    logger.warning(
                        "Explorer failed. Proceeding with limited context."
                    )

                # Phase 2: Scanner Agent (Web Vuln Scan)
                logger.info("Phase 2: Launching Scanner Agent")
                scanner_results: Dict[str, Any] = {}
                with tracer.start_as_current_span("scanner_agent"):
                    with AGENT_DURATION.labels(agent_name="scanner").time():
                        try:
                            scanner_results = await scanner_agent(target)
                            mission_report["scanner"] = scanner_results

                            # Record metrics
                            if scanner_results and "vulnerabilities" in scanner_results:
                                for v in scanner_results["vulnerabilities"]:
                                    VULN_FOUND.labels(
                                        severity=v.get("severity", "unknown")
                                    ).inc()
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
                attacker_results: Dict[str, Any] = {}

                if self.sandbox_mode in safe_modes:
                    logger.info(
                        f"Phase 4: Launching Attacker Agent ({self.sandbox_mode} mode)"
                    )

                    # HUMAN APPROVAL CHECK
                    approval = HumanApprovalNode()
                    approved = await approval.request_approval(
                        action="Execute Exploits",
                        details={
                            "Target": target,
                            "Sandbox Mode": self.sandbox_mode,
                            "Vulnerabilities": len(
                                scanner_results.get("vulnerabilities", [])
                            )
                        }
                    )

                    if not approved:
                        logger.warning("Exploitation denied by user.")
                        mission_report["attacker"] = {
                            "status": "skipped",
                            "reason": "user_denied"
                        }
                    else:
                        with tracer.start_as_current_span("attacker_agent"):
                            with AGENT_DURATION.labels(agent_name="attacker").time():
                                try:
                                    vulns = scanner_results.get("vulnerabilities", [])
                                    if vulns:
                                        if use_swarm:
                                            logger.info("Activating Adversarial Swarm...")
                                            swarm = AdversarialSwarm(target, vulns)
                                            swarm_results = await swarm.spawn_swarm(count=3)
                                            mission_report["swarm"] = swarm_results

                                            if swarm_results["success"]:
                                                # Use best agent's result
                                                best_details = swarm_results["best_agent"]["details"]
                                                attacker_results = best_details
                                                # Normalize for report
                                                attacker_results["success"] = True
                                            else:
                                                attacker_results = {
                                                    "success": False,
                                                    "status": "failed"
                                                }
                                        else:
                                            # Standard single agent
                                            attacker_results = await attacker_agent(
                                                target,
                                                vulns,
                                                learning_system=self.learning_system
                                            )

                                        mission_report["attacker"] = attacker_results
                                    else:
                                        logger.info(
                                            "Skipping exploitation: No vulnerabilities found"
                                        )
                                        mission_report["attacker"] = {
                                            "status": "skipped",
                                            "reason": "no_vulns"
                                        }
                                except Exception as e:
                                    logger.error(f"Attacker agent failed: {e}")
                                    mission_report["attacker"] = {"error": str(e)}
                else:
                    logger.warning(
                        f"Skipping exploitation: Not allowed in '{self.sandbox_mode}' mode"
                    )
                    mission_report["attacker"] = {
                        "status": "skipped",
                        "reason": "unsafe_mode"
                    }

                # Phase 4.5: Stealth Agent (Post-Exploitation)
                if (
                    self.sandbox_mode in safe_modes and
                    attacker_results.get("success")
                ):
                    logger.info("Phase 4.5: Launching Stealth Agent")
                    with tracer.start_as_current_span("stealth_agent"):
                        with AGENT_DURATION.labels(agent_name="stealth").time():
                            try:
                                # Retrieve session ID from exploit result
                                exploit_data = attacker_results.get(
                                    "exploit_result", {}
                                )
                                session_id = exploit_data.get("session_id")

                                if session_id:
                                    logger.info(f"Using Session ID: {session_id}")
                                    stealth_results = await stealth_agent(
                                        target,
                                        session_id=int(session_id)
                                    )
                                    mission_report["stealth"] = stealth_results
                                else:
                                    logger.warning(
                                        "Exploitation successful but no session ID returned"
                                    )
                                    mission_report["stealth"] = {
                                        "status": "skipped",
                                        "reason": "missing_session_id"
                                    }
                            except Exception as e:
                                logger.error(f"Stealth agent failed: {e}")
                                mission_report["stealth"] = {"error": str(e)}

                # Phase 5: Remediator Agent
                logger.info("Phase 5: Launching Remediator Agent")
                with tracer.start_as_current_span("remediator_agent"):
                    with AGENT_DURATION.labels(agent_name="remediator").time():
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
                                    "description": (
                                        f"Target confirmed exploitable via "
                                        f"{attacker_results.get('exploit_plan', {}).get('module')}"
                                    )
                                })

                            if all_findings:
                                remediator_results = await remediator_agent(
                                    target,
                                    all_findings
                                )
                                mission_report["remediator"] = remediator_results
                            else:
                                logger.info("No findings to remediate")
                                mission_report["remediator"] = {
                                    "status": "skipped",
                                    "reason": "no_findings"
                                }

                        except Exception as e:
                            logger.error(f"Remediator agent failed: {e}")
                            mission_report["remediator"] = {"error": str(e)}

                # Phase 6: Quantum Agent (Future Proofing)
                logger.info("Phase 6: Launching Quantum Agent")
                with tracer.start_as_current_span("quantum_agent"):
                    with AGENT_DURATION.labels(agent_name="quantum").time():
                        try:
                            quantum_results = await quantum_agent(target)
                            mission_report["quantum"] = quantum_results
                        except Exception as e:
                            logger.error(f"Quantum agent failed: {e}")
                            mission_report["quantum"] = {"error": str(e)}

                MISSION_COUNTER.labels(status="success").inc()

            except Exception as e:
                span.record_exception(e)
                MISSION_COUNTER.labels(status="failed").inc()
                logger.critical(f"Critical Mission Failure: {e}", exc_info=True)
                mission_report["error"] = str(e)
                mission_report["status"] = "failed"
            finally:
                # --- CLEANUP ---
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

            # --- CONTINUOUS LEARNING ---
            try:
                self.continuous_learning.train_on_mission(mission_report)
            except Exception as e:
                logger.error(f"Continuous learning update failed: {e}")

            logger.info("Mission complete")
            return mission_report
