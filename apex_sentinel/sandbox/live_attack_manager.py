import logging
import os
import json
import asyncio
import socket
import secrets
from datetime import datetime
from typing import Dict, Any, Optional

import netifaces
import websockets

from apex_sentinel.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

class SecurityError(Exception):
    """Raised when security protocols are violated"""
    pass

class LiveAttackManager:
    """
    UNRESTRICTED attack mode for air-gapped R&D environments.
    
    WARNING: This mode disables ALL safety protocols and ethical constraints.
    Only use in COMPLETELY ISOLATED, AIR-GAPPED networks designed for this purpose.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.verified_airgap = False
        self.authorization_verified = False
        self.unrestricted_mode = False
        self.telemetry_ws = None
        self.feedback_ws = None
        self.kill_switch_token = secrets.token_urlsafe(32)
        self.strategy_modifiers = {}
        self.successful_vectors = []
    
    async def verify_airgap(self) -> bool:
        """Verify network is completely air-gapped"""
        logger.info("Verifying air-gap status...")
        
        # 1. Check no internet connectivity
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=3)
            logger.critical("INTERNET CONNECTIVITY DETECTED - NOT AIR-GAPPED!")
            return False
        except (socket.timeout, socket.error, OSError):
            pass  # Good - no internet
        
        # 2. Check for air-gap marker
        airgap_marker = self.config.get("external_verification_marker", "/etc/AIRGAP_ENVIRONMENT")
        if not os.path.exists(airgap_marker):
            logger.error(f"Air-gap marker {airgap_marker} not found!")
            return False
        
        # 3. Verify marker contents
        try:
            with open(airgap_marker) as f:
                marker_data = f.read()
                if "AUTHORIZED_FOR_OFFENSIVE_RESEARCH" not in marker_data:
                    logger.error("Marker file does not contain authorization signature")
                    return False
        except Exception as e:
            logger.error(f"Error reading marker file: {e}")
            return False
        
        # 4. Check routing table - should only have local routes
        try:
            gateways = netifaces.gateways()
            if 'default' in gateways:
                # Check if default gateway is local (e.g. docker bridge) or real
                # This is a heuristic; strict air-gaps often have NO default gateway
                logger.warning("Default gateway found. Verify this is strictly local/isolated.")
        except Exception as e:
            logger.error(f"Error checking gateways: {e}")
            return False
        
        self.verified_airgap = True
        logger.info("Air-gap verification PASSED")
        return True
    
    async def verify_authorization(self) -> bool:
        """Verify written authorization for unrestricted testing"""
        auth_file = self.config.get("live_authorization_file")
        if not auth_file or not os.path.exists(auth_file):
            logger.error("Authorization file not found!")
            return False
        
        try:
            with open(auth_file) as f:
                auth_data = json.load(f)
            
            # Check required fields
            required = ["organization", "authorized_by", "purpose", 
                       "expiry_date", "network_scope"]
            if not all(field in auth_data for field in required):
                logger.error("Authorization missing required fields!")
                return False
            
            # Check not expired
            expiry = datetime.fromisoformat(auth_data["expiry_date"])
            if datetime.now() > expiry:
                logger.error("Authorization expired!")
                return False
            
            # Verify purpose is defensive R&D
            if "defensive" not in auth_data["purpose"].lower():
                logger.error("Authorization not for defensive R&D!")
                return False
            
            self.authorization_verified = True
            logger.info("Authorization verification PASSED")
            return True
            
        except Exception as e:
            logger.error(f"Failed to verify authorization: {e}")
            return False
    
    async def enable_unrestricted_mode(self):
        """Enable unrestricted attack mode after verification"""
        if not self.verified_airgap:
            raise SecurityError("Air-gap not verified!")
        
        if not self.authorization_verified:
            raise SecurityError("Authorization not verified!")
        
        # Final confirmation
        logger.warning("=" * 80)
        logger.warning("ENABLING UNRESTRICTED LIVE ATTACK MODE")
        logger.warning("All safety protocols will be DISABLED")
        logger.warning("System will act as REAL ADVERSARY")
        logger.warning("=" * 80)
        
        # Setup kill switch listener
        await self._setup_kill_switch()
        
        # Setup telemetry export to defensive system
        await self._setup_telemetry_export()
        
        # Setup bidirectional learning
        await self._setup_learning_feedback()
        
        self.unrestricted_mode = True
        logger.critical("UNRESTRICTED MODE ACTIVE - ACTING AS REAL ADVERSARY")
    
    async def _setup_kill_switch(self):
        """Emergency kill switch with authentication"""
        kill_port = self.config.get("live_kill_switch_port", 9999)
        
        async def kill_switch_listener():
            server = await asyncio.start_server(
                self._handle_kill_command, 
                '0.0.0.0', 
                kill_port
            )
            async with server:
                await server.serve_forever()
        
        asyncio.create_task(kill_switch_listener())
        logger.info(f"Kill switch active on port {kill_port} (auth token: {self.kill_switch_token})")
    
    async def _handle_kill_command(self, reader, writer):
        """Authenticated kill command handler"""
        data = await reader.read(1024)
        command = data.decode().strip()
        
        if command == f"KILL_{self.kill_switch_token}":
            logger.critical("KILL SWITCH ACTIVATED WITH VALID TOKEN - EMERGENCY SHUTDOWN")
            self.unrestricted_mode = False
            if self.telemetry_ws:
                await self.telemetry_ws.close()
            if self.feedback_ws:
                await self.feedback_ws.close()
            
            writer.write(b"SYSTEM_HALTED")
            await writer.drain()
            writer.close()
            await writer.wait_closed()
            os._exit(0)
        else:
            logger.warning("Invalid kill command received")
            writer.write(b"INVALID_COMMAND")
            await writer.drain()
            writer.close()
    
    async def _setup_telemetry_export(self):
        """Real-time telemetry export to defensive system"""
        self.telemetry_endpoint = self.config.get("live_telemetry_endpoint")
        if self.telemetry_endpoint:
            try:
                self.telemetry_ws = await websockets.connect(self.telemetry_endpoint)
                logger.info(f"Telemetry streaming to {self.telemetry_endpoint}")
            except Exception as e:
                logger.error(f"Failed to connect to telemetry endpoint: {e}")

    async def _stream_telemetry(self, data: Dict[str, Any]):
        if self.telemetry_ws:
            try:
                await self.telemetry_ws.send(json.dumps(data))
            except Exception as e:
                logger.error(f"Failed to stream telemetry: {e}")
    
    async def _setup_learning_feedback(self):
        """Bidirectional learning between attacker and defender"""
        feedback_api = self.config.get("live_learning_api")
        if feedback_api:
            try:
                self.feedback_ws = await websockets.connect(feedback_api)
                asyncio.create_task(self._learning_feedback_loop())
                logger.info("Bidirectional learning active")
            except Exception as e:
                logger.error(f"Failed to connect to learning API: {e}")
    
    async def _learning_feedback_loop(self):
        """Continuous learning loop"""
        if not self.feedback_ws:
            return

        while self.unrestricted_mode:
            try:
                feedback = await self.feedback_ws.recv()
                detection_data = json.loads(feedback)
                
                if detection_data.get("detected"):
                    logger.info(f"Detected by: {detection_data.get('detection_method')}")
                    await self._adapt_to_detection(detection_data)
                else:
                    logger.info("Attack succeeded - reinforcing technique")
                    await self._reinforce_technique(detection_data)
                
                await self.feedback_ws.send(json.dumps({"received": True}))
            except Exception as e:
                logger.error(f"Error in feedback loop: {e}")
                await asyncio.sleep(5)
    
    async def _adapt_to_detection(self, detection_data: dict):
        """Adapt attack techniques when detected"""
        method = detection_data.get("detection_method", "")
        logger.info(f"Adapting strategy to evade: {method}")
        
        # Update strategy state
        self.strategy_modifiers['stealth_level'] = 'paranoid'
        self.strategy_modifiers['timing'] = 'slow'
        self.strategy_modifiers['evasion_techniques'] = True
        
        await self._stream_telemetry({
            "event": "strategy_adaptation",
            "trigger": method,
            "new_state": self.strategy_modifiers
        })
    
    async def _reinforce_technique(self, detection_data: dict):
        """Reinforce successful techniques"""
        logger.info("Reinforcing successful attack vector")
        
        self.successful_vectors.append({
            "timestamp": datetime.now().isoformat(),
            "data": detection_data
        })

    async def execute_unrestricted(self, target: str, objective: str):
        """Execute attack with NO restrictions"""
        if not self.unrestricted_mode:
            raise SecurityError("Unrestricted mode not enabled!")
        
        logger.critical(f"Executing unrestricted attack on {target}")
        
        await self._stream_telemetry({
            "event": "attack_start",
            "target": target,
            "objective": objective,
            "timestamp": datetime.now().isoformat()
        })
        
        # LIVE ATTACK EXECUTION
        registry = ToolRegistry()
        results = {"target": target, "steps": []}
        
        try:
            # 1. Reconnaissance
            nmap = registry.get("nmap")
            if nmap:
                logger.info(f"Live Attack: Launching Nmap against {target}")
                # Adjust timing based on strategy
                options = "-sV -T4 -Pn"
                if self.strategy_modifiers.get('stealth_level') == 'paranoid':
                    options = "-sV -T2 -Pn --scan-delay 500ms"
                
                scan_result = await nmap.run(target=target, options=options)
                results["steps"].append({"tool": "nmap", "result": scan_result})
                await self._stream_telemetry({"event": "scan_complete", "data": scan_result})
            
            # 2. Exploitation (if available)
            msf = registry.get("metasploit")
            if msf:
                logger.info(f"Live Attack: Attempting exploitation on {target}")
                # Execute exploit based on objective
                exploit_res = await msf.execute(
                    target=target, 
                    exploit_path="exploit/multi/handler", # Default/Placeholder for logic mapping
                    payload="generic/shell_reverse_tcp"
                )
                results["steps"].append({"tool": "metasploit", "result": exploit_res})
                await self._stream_telemetry({"event": "exploit_attempt", "data": exploit_res})
                
        except Exception as e:
            logger.error(f"Live attack execution failed: {e}")
            results["error"] = str(e)
        
        return {"status": "executed", "mode": "unrestricted", "results": results}
