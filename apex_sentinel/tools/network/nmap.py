import asyncio
import shutil
import logging
import ipaddress
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Optional, Dict, Any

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

    def get_input_schema(self) -> Dict[str, Any]:
        """Return JSON schema for Nmap tool inputs."""
        return {
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "description": "IP address or domain name to scan",
                    "pattern": "^(?:[0-9]{1,3}\\.){3}[0-9]{1,3}$|^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\\.)+[a-zA-Z]{2,63}$|localhost$"
                },
                "ports": {
                    "type": "string",
                    "description": "Port range to scan (e.g., '1-1000', '80,443', '22,80,443')",
                    "default": "1-1000",
                    "pattern": "^([0-9]{1,5}(-[0-9]{1,5})?)(,[0-9]{1,5}(-[0-9]{1,5})?)*$"
                },
                "scan_type": {
                    "type": "string",
                    "enum": ["syn", "connect", "version", "quick", "comprehensive"],
                    "description": "Type of scan to perform",
                    "default": "syn"
                }
            },
            "required": ["target"],
            "additionalProperties": False
        }

    @retry_with_backoff(retries=2, backoff_in_seconds=2.0, exceptions=(TimeoutError, RuntimeError))
    async def execute(self, target: str, ports: str = "1-1000", scan_type: str = "syn", **kwargs) -> dict:
        """
        Run actual nmap scan using subprocess
        Enhanced with script scanning and OS detection for better vulnerability intelligence
        """
        if not shutil.which(settings.nmap_path):
            raise RuntimeError("Nmap is not installed or not found in path")

        logging.info(f"Starting nmap scan on {target} ports={ports} type={scan_type}")

        # Build command
        cmd = [settings.nmap_path, "-oX", "-"]
        cmd.extend(["-p", ports])
        
        # Enhanced scan types with script scanning and version detection
        if scan_type == "syn":
            cmd.extend(["-sS", "-sV", "-sC"])  # SYN scan with version and default scripts
        elif scan_type == "connect":
            cmd.extend(["-sT", "-sV", "-sC"])  # Connect scan with version and default scripts
        elif scan_type == "version":
            cmd.extend(["-sV", "-sC", "--version-intensity", "5"])  # Intensive version detection with scripts
        elif scan_type == "quick":
            cmd.extend(["-T4", "-F", "-sV"])  # Fast scan with basic version detection
        elif scan_type == "comprehensive":
            cmd.extend(["-sS", "-sV", "-sC", "-O", "-T4", "--script=vuln"])  # Full scan with vuln scripts
        
        # Add additional options for better detection
        cmd.extend(["--open"])  # Only show open ports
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
                
                # Extract OS information if available
                os_info = None
                os_elem = host.find("os")
                if os_elem is not None:
                    os_match = os_elem.find("osmatch")
                    if os_match is not None:
                        os_info = {
                            "name": os_match.get("name"),
                            "accuracy": os_match.get("accuracy"),
                            "type": "os_detection"
                        }
                
                ports_elem = host.find("ports")
                if ports_elem is not None:
                    for port_elem in ports_elem.findall("port"):
                        port_id = int(port_elem.get("portid"))
                        state = port_elem.find("state").get("state")
                        
                        service_elem = port_elem.find("service")
                        service_name = "unknown"
                        service_version = None
                        service_product = None
                        service_extrainfo = None
                        
                        if service_elem is not None:
                            service_name = service_elem.get("name", "unknown")
                            service_product = service_elem.get("product")
                            service_version = service_elem.get("version")
                            service_extrainfo = service_elem.get("extrainfo")
                            
                            # Construct comprehensive version string
                            version_parts = []
                            if service_product:
                                version_parts.append(service_product)
                            if service_version:
                                version_parts.append(service_version)
                            if service_extrainfo:
                                version_parts.append(f"({service_extrainfo})")
                            
                            if version_parts:
                                service_version = " ".join(version_parts)
                        
                        # Extract script outputs for vulnerability intelligence
                        script_outputs = {}
                        scripts_elem = port_elem.find("scripts")
                        if scripts_elem is not None:
                            for script_elem in scripts_elem.findall("script"):
                                script_id = script_elem.get("id")
                                script_output = script_elem.get("output")
                                if script_id and script_output:
                                    script_outputs[script_id] = script_output
                        
                        port_obj = Port(
                            number=port_id,
                            state=state,
                            service=service_name,
                            version=service_version
                        )
                        
                        # Store script outputs in port metadata if needed
                        if script_outputs:
                            port_dict = port_obj.to_dict()
                            port_dict["script_outputs"] = script_outputs
                            found_ports.append(port_dict)
                        else:
                            found_ports.append(port_obj)
                        
                        if service_name != "unknown":
                            service_obj = Service(
                                name=service_name,
                                version=service_version
                            )
                            found_services.append(service_obj)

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
            
            # Convert to dict and add OS info if available
            result_dict = result.to_dict()
            if 'os_info' in locals() and os_info:
                result_dict['os_info'] = os_info
            
            return result_dict

        except ET.ParseError as e:
            logging.error(f"Failed to parse Nmap XML: {e}")
            raise ValueError("Invalid Nmap XML output")
