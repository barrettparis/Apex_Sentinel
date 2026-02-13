import asyncio
import shutil
import logging
import ipaddress
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Optional

from apex_sentinel.tools.base import BaseTool
from apex_sentinel.models.core import ScanResult, Target, Port, Service
from apex_sentinel.core.config import settings
from apex_sentinel.utils.retry import retry_with_backoff

class NmapTool(BaseTool):
    name = "nmap"
    description = "Network port scanner using Nmap"

    def __init__(self):
        if not shutil.which(settings.nmap_path):
            logging.warning(f"Nmap binary not found at {settings.nmap_path}")

    def validate_input(self, **kwargs) -> bool:
        if "target" not in kwargs:
            return False
            
        target = kwargs["target"]
        # Reuse Target model validation
        try:
            try:
                Target(ip=target)
                return True
            except ValueError:
                Target(domain=target)
                return True
        except ValueError:
            return False

    @retry_with_backoff(retries=2, backoff_in_seconds=2.0, exceptions=(TimeoutError, RuntimeError))
    async def execute(self, target: str, ports: str = "1-1000", scan_type: str = "syn", **kwargs) -> dict:
        """
        Run actual nmap scan using subprocess
        """
        if not shutil.which(settings.nmap_path):
            raise RuntimeError("Nmap is not installed or not found in path")

        logging.info(f"Starting nmap scan on {target} ports={ports} type={scan_type}")

        # Build command
        cmd = [settings.nmap_path, "-oX", "-"]
        cmd.extend(["-p", ports])
        
        if scan_type == "syn":
            cmd.append("-sS")
        elif scan_type == "connect":
            cmd.append("-sT")
        elif scan_type == "version":
            cmd.append("-sV")
        elif scan_type == "quick":
            cmd.extend(["-T4", "-F"])
        
        cmd.append(target)

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            # 5 minute timeout
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=300)
            except asyncio.TimeoutError:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                raise TimeoutError("Nmap scan timed out after 5 minutes")

            # SANITIZATION START
            # Decode and sanitize output before processing
            stdout_str = self._sanitize_output(stdout.decode(errors='replace'))
            stderr_str = self._sanitize_output(stderr.decode(errors='replace'))
            # SANITIZATION END

            if process.returncode != 0:
                logging.error(f"Nmap failed: {stderr_str}")
                raise RuntimeError(f"Nmap execution failed: {stderr_str}")

            # Parse output but also return raw XML
            result = self._parse_output(stdout_str, target, ports, scan_type)
            result['raw_output'] = stdout_str
            return result

        except Exception as e:
            logging.error(f"Error executing nmap: {str(e)}")
            raise

    def _parse_output(self, xml_content: str, target_input: str, ports: str, scan_type: str) -> dict:
        try:
            root = ET.fromstring(xml_content)
            found_ports = []
            found_services = []
            
            for host in root.findall("host"):
                status = host.find("status")
                if status is not None and status.get("state") != "up":
                    continue
                
                ports_elem = host.find("ports")
                if ports_elem is not None:
                    for port_elem in ports_elem.findall("port"):
                        port_id = int(port_elem.get("portid"))
                        state = port_elem.find("state").get("state")
                        
                        service_elem = port_elem.find("service")
                        service_name = "unknown"
                        service_version = None
                        
                        if service_elem is not None:
                            service_name = service_elem.get("name", "unknown")
                            product = service_elem.get("product")
                            version = service_elem.get("version")
                            if product and version:
                                service_version = f"{product} {version}"
                            elif product:
                                service_version = product
                        
                        found_ports.append(Port(
                            number=port_id,
                            state=state,
                            service=service_name,
                            version=service_version
                        ))
                        
                        if service_name != "unknown":
                            found_services.append(Service(
                                name=service_name,
                                version=service_version
                            ))

            # Construct Target model
            target_kwargs = {"port_range": ports, "scan_type": scan_type}
            try:
                ipaddress.ip_address(target_input)
                target_kwargs["ip"] = target_input
            except ValueError:
                target_kwargs["domain"] = target_input
            
            target_obj = Target(**target_kwargs)

            result = ScanResult(
                target=target_obj,
                ports=found_ports,
                services=found_services,
                timestamp=datetime.now()
            )
            
            return result.to_dict()

        except ET.ParseError as e:
            logging.error(f"Failed to parse Nmap XML: {e}")
            raise ValueError("Invalid Nmap XML output")
