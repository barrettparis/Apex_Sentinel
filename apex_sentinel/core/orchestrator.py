import logging
import os
from typing import Dict, Any, Optional
from apex_sentinel.agents.explorer import explorer_agent
from apex_sentinel.agents.scanner import scanner_agent
from apex_sentinel.core.config import settings
from apex_sentinel.sandbox.docker_manager import DockerSandboxManager
from apex_sentinel.sandbox.mirage_generator import MirageGenerator
from apex_sentinel.sandbox.external_manager import ExternalSandboxManager
from apex_sentinel.sandbox.live_attack_manager import LiveAttackManager, SecurityError

logger = logging.getLogger(__name__)

class Orchestrator:
    """
    Orchestrates the execution of multiple agents for a complete mission.
    Supports multiple sandbox modes.
    """
    
    def __init__(self, sandbox_mode: Optional[str] = None):
        self.sandbox_mode = sandbox_mode or settings.sandbox_mode
        self.sandbox = None
        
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
        
        try:
            # --- SANDBOX SETUP ---
            if self.sandbox_mode == "docker":
                logger.info("Setting up Docker sandbox...")
                await self.sandbox.create_isolated_network()
                # For demo purposes, we might spawn a target if the user requested it
                # But typically 'target' is provided. 
                # If target is 'auto', we spawn one.
                if target == "auto":
                    container = await self.sandbox.spawn_vulnerable_target()
                    # Get IP of container
                    target = container.attrs['NetworkSettings']['Networks'][self.sandbox.network_name]['IPAddress']
                    logger.info(f"Auto-spawned target at {target}")
                    mission_report["target"] = target

            elif self.sandbox_mode == "mirage":
                logger.info("Generating Mirage topology...")
                await self.sandbox.generate_topology()
                await self.sandbox.inject_traffic()
                # In mirage mode, we might pick a random target or scan the subnet
                if target == "auto":
                    # Just pick the first web service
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
                
                # In external mode, we might execute tools remotely via the sandbox manager
                # For now, we'll assume the agents can reach the target directly 
                # OR we need to proxy agent commands through the sandbox manager.
                # This architecture update is complex; for now we proceed assuming connectivity.

            elif self.sandbox_mode == "live":
                logger.critical("Activating LIVE ATTACK mode...")
                if not await self.sandbox.verify_airgap():
                    raise SecurityError("Air-gap verification FAILED! Aborting.")
                if not await self.sandbox.verify_authorization():
                    raise SecurityError("Authorization verification FAILED! Aborting.")
                
                await self.sandbox.enable_unrestricted_mode()
                logger.critical("Acting as real adversary - no restrictions")
                
                results = await self.sandbox.execute_unrestricted(target, "full_compromise")
                mission_report["live_results"] = results
                return mission_report

            # --- AGENT EXECUTION ---
            
            # Phase 1: Explorer Agent (Recon & Port Scan)
            logger.info("Phase 1: Launching Explorer Agent")
            try:
                explorer_results = await explorer_agent(target)
                mission_report["explorer"] = explorer_results
            except Exception as e:
                logger.error(f"Explorer agent failed: {e}")
                mission_report["explorer"] = {"error": str(e)}
                
            # Phase 2: Scanner Agent (Web Vuln Scan)
            logger.info("Phase 2: Launching Scanner Agent")
            try:
                scanner_results = await scanner_agent(target)
                mission_report["scanner"] = scanner_results
            except Exception as e:
                logger.error(f"Scanner agent failed: {e}")
                mission_report["scanner"] = {"error": str(e)}
                
        except Exception as e:
            logger.error(f"Mission execution failed: {e}")
            mission_report["error"] = str(e)
        finally:
            # --- CLEANUP ---
            if self.sandbox_mode == "docker":
                await self.sandbox.cleanup()
            elif self.sandbox_mode == "mirage":
                # Mirage uses the docker manager for cleanup
                await self.sandbox.sandbox.cleanup() 
            elif self.sandbox_mode == "external":
                await self.sandbox.disconnect()
            
        logger.info("Mission complete")
        return mission_report
