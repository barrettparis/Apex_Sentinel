import logging
import ipaddress
import paramiko
import aiohttp
import netifaces
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

class SecurityError(Exception):
    """Raised when security protocols are violated"""
    pass

class ExternalSandboxManager:
    """
    Connect to externally-managed sandbox environments
    (separate VMs, cloud labs, physical test networks, etc.)
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.connection_type = config.get("connection_type")
        self.verified = False
        self.ssh_client: Optional[paramiko.SSHClient] = None
    
    async def verify_sandbox(self) -> bool:
        """
        Verify we're connected to a sandbox environment, NOT production!
        """
        logger.info("Verifying external sandbox environment...")
        
        if self.connection_type == "ssh":
            return await self._verify_ssh()
        elif self.connection_type == "api":
            return await self._verify_api()
        elif self.connection_type == "vpn":
            return await self._verify_vpn()
        
        return False

    async def _verify_ssh(self) -> bool:
        if not self.ssh_client:
            logger.error("Cannot verify SSH sandbox: Not connected")
            return False

        try:
            # 1. Verify sandbox marker/flag exists
            marker = self.config.get("verification_marker", "/etc/SANDBOX_ENVIRONMENT")
            stdin, stdout, stderr = self.ssh_client.exec_command(f"cat {marker}")
            if stdout.channel.recv_exit_status() != 0:
                logger.error(f"Sandbox marker {marker} not found on remote host!")
                return False
            
            self.verified = True
            logger.info("External sandbox verified successfully via SSH")
            return True
            
        except Exception as e:
            logger.error(f"Verification failed: {e}")
            return False

    async def _verify_api(self) -> bool:
        """Verify API endpoint is reachable and identifies as a sandbox"""
        url = self.config.get("host")
        if not url: 
            return False
            
        if not url.startswith("http"):
            url = f"https://{url}"
            
        try:
            # Check specific sandbox health/info endpoint
            target_url = f"{url.rstrip('/')}/info"
            async with aiohttp.ClientSession() as session:
                async with session.get(target_url, timeout=5, ssl=False) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        # Check for specific sandbox signature
                        if data.get("environment") == "sandbox":
                            self.verified = True
                            logger.info("API Sandbox verified via /info endpoint")
                            return True
            logger.warning("API endpoint reachable but did not return valid sandbox signature")
            return False
        except Exception as e:
            logger.error(f"API verification failed: {e}")
            return False

    async def _verify_vpn(self) -> bool:
        """Verify VPN interface exists and has an IP address"""
        interface = self.config.get("interface", "tun0")
        try:
            if interface not in netifaces.interfaces():
                logger.error(f"VPN interface {interface} not found")
                return False
                
            addrs = netifaces.ifaddresses(interface)
            if netifaces.AF_INET in addrs:
                ip_info = addrs[netifaces.AF_INET][0]
                logger.info(f"VPN verified: {interface} is up with IP {ip_info['addr']}")
                self.verified = True
                return True
            
            logger.warning(f"VPN interface {interface} exists but has no IPv4 address")
            return False
        except Exception as e:
            logger.error(f"VPN verification failed: {e}")
            return False
    
    async def connect(self):
        """Establish connection to external sandbox"""
        logger.info(f"Connecting to external sandbox ({self.connection_type})...")
        
        if self.connection_type == "ssh":
            try:
                self.ssh_client = paramiko.SSHClient()
                self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                
                key_file = self.config.get("key_file")
                
                self.ssh_client.connect(
                    hostname=self.config["host"],
                    username=self.config["username"],
                    password=self.config.get("password"),
                    key_filename=key_file if key_file else None,
                    timeout=10
                )
                logger.info(f"SSH connection established to {self.config['host']}")
                
                # Verify immediately after connection
                if not await self.verify_sandbox():
                    await self.disconnect()
                    raise SecurityError(
                        "Cannot verify sandbox environment! "
                        "Disconnected to prevent accidental production testing."
                    )
                    
            except Exception as e:
                logger.error(f"Failed to connect via SSH: {e}")
                raise ConnectionError(f"SSH connection failed: {e}")
        
        elif self.connection_type == "api":
            # Live API Connectivity Check
            try:
                url = self.config.get("host")
                if not url:
                    raise ValueError("Host URL required for API connection")
                    
                if not url.startswith("http"):
                    url = f"https://{url}"
                    
                async with aiohttp.ClientSession() as session:
                    async with session.get(url, timeout=5, ssl=False) as resp:
                        if resp.status < 500:
                            # We don't set verified=True here anymore, we rely on verify_sandbox()
                            logger.info(f"API connection established to {url}")
                        else:
                            raise ConnectionError(f"API returned status {resp.status}")
                
                if not await self.verify_sandbox():
                    raise SecurityError("Cannot verify sandbox environment via API!")

            except Exception as e:
                logger.error(f"Failed to connect via API: {e}")
                raise ConnectionError(f"API connection failed: {e}")
        
        elif self.connection_type == "vpn":
            # Live VPN Interface Check
            if not await self.verify_sandbox():
                 raise SecurityError("Cannot verify VPN sandbox environment!")
    
    async def execute_tool(self, tool: str, args: List[str], target: str) -> Dict[str, Any]:
        """
        Execute security tool in external sandbox
        """
        if not self.verified:
            raise SecurityError("Sandbox not verified!")
        
        # Verify target is within allowed range
        if not self._is_target_allowed(target):
            raise SecurityError(f"Target {target} not in allowed range")
        
        cmd_str = f"{tool} {' '.join(args)}"
        logger.info(f"Executing in sandbox: {cmd_str}")
        
        if self.connection_type == "ssh":
            if not self.ssh_client:
                raise ConnectionError("SSH client not connected")
                
            stdin, stdout, stderr = self.ssh_client.exec_command(cmd_str)
            
            # Read output
            out = stdout.read().decode()
            err = stderr.read().decode()
            exit_code = stdout.channel.recv_exit_status()
            
            return {
                "stdout": out,
                "stderr": err,
                "exit_code": exit_code
            }
            
        return {}
    
    def _is_target_allowed(self, target: str) -> bool:
        """Verify target is within configured sandbox range"""
        allowed_ranges = self.config.get("allowed_networks", [])
        
        # Handle comma-separated string from env vars
        if isinstance(allowed_ranges, str):
            allowed_ranges = [n.strip() for n in allowed_ranges.split(",") if n.strip()]
            
        if not allowed_ranges:
            logger.warning("No allowed networks configured! Denying all targets.")
            return False

        try:
            # Try to parse target as IP
            target_ip = ipaddress.ip_address(target)
            
            for network_str in allowed_ranges:
                try:
                    network = ipaddress.ip_network(network_str)
                    if target_ip in network:
                        return True
                except ValueError:
                    logger.warning(f"Invalid allowed network configuration: {network_str}")
                    continue
                    
        except ValueError:
            # Target is likely a domain
            logger.warning(f"Target {target} is not an IP. Cannot validate against allowed networks without resolution.")
            # In a real scenario, we should resolve this on the sandbox side or fail
            return False
        
        logger.error(f"Target {target} denied. Not in allowed ranges: {allowed_ranges}")
        return False
    
    async def get_sandbox_info(self) -> dict:
        """Get information about the external sandbox environment"""
        return {
            "type": "external",
            "connection_type": self.connection_type,
            "host": self.config.get("host"),
            "allowed_networks": self.config.get("allowed_networks", []),
            "verified": self.verified
        }
    
    async def disconnect(self):
        """Clean disconnect from external sandbox"""
        if self.connection_type == "ssh" and self.ssh_client:
            self.ssh_client.close()
            self.ssh_client = None
            self.verified = False
            logger.info("Disconnected from external sandbox")
