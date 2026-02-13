import asyncio
import logging
import json
import shutil
import re
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class ToolExecutor:
    """
    Safely executes external tools with:
    - Timeout handling
    - Error recovery
    - Output parsing
    - Resource cleanup
    """
    
    def __init__(self, timeout: int = 300):
        self.timeout = timeout
    
    async def run_nmap(self, target: str, options: str = "-sV -sC -A --open") -> Dict:
        """Execute nmap with full error handling"""
        if not shutil.which("nmap"):
            return {'success': False, 'error': 'nmap binary not found'}

        try:
            # Split options safely
            cmd = ["nmap"] + options.split() + [target]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.timeout
                )
            except asyncio.TimeoutError:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                logger.error(f"nmap timeout on {target}")
                return {'success': False, 'error': 'timeout'}
            
            stdout_str = stdout.decode(errors='replace')
            stderr_str = stderr.decode(errors='replace')

            if process.returncode != 0:
                return {'success': False, 'error': stderr_str or "Unknown nmap error"}

            # Parse nmap output
            return self._parse_nmap(stdout_str)
            
        except Exception as e:
            logger.error(f"nmap execution failed: {e}")
            return {'success': False, 'error': str(e)}
    
    async def run_nuclei(self, target: str, templates_dir: str = None) -> List[Dict]:
        """Execute nuclei with proper JSON parsing"""
        if not shutil.which("nuclei"):
            logger.error("nuclei binary not found")
            return []

        try:
            cmd = [
                'nuclei',
                '-u', target,
                '-json',
                '-timeout', str(min(self.timeout // 60, 10)) # Nuclei timeout is in minutes usually, or seconds depending on version. Using seconds here assuming newer version or wrapper handling.
                # Actually nuclei -timeout is seconds in newer versions, minutes in older. Let's assume seconds for safety or check version.
                # Safer to rely on asyncio timeout.
            ]
            
            if templates_dir:
                cmd.extend(['-t', templates_dir])
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.timeout
                )
            except asyncio.TimeoutError:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                return []
            
            # Parse JSON results
            results = []
            for line in stdout.decode(errors='replace').split('\n'):
                if line.strip():
                    try:
                        results.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
            
            return results
            
        except Exception as e:
            logger.error(f"nuclei execution failed: {e}")
            return []

    async def run_subfinder(self, target: str) -> List[str]:
        """Execute subfinder"""
        if not shutil.which("subfinder"):
            return []
            
        try:
            cmd = ['subfinder', '-d', target, '-silent', '-json']
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.timeout
                )
            except asyncio.TimeoutError:
                try: process.kill()
                except: pass
                return []

            subdomains = []
            for line in stdout.decode(errors='replace').split('\n'):
                if line.strip():
                    try:
                        data = json.loads(line)
                        if 'host' in data:
                            subdomains.append(data['host'])
                    except: pass
            return subdomains
        except Exception as e:
            logger.error(f"subfinder failed: {e}")
            return []

    async def run_httpx(self, targets: List[str]) -> List[str]:
        """Execute httpx"""
        if not shutil.which("httpx"):
            return []
            
        try:
            # Pass targets via stdin
            cmd = ['httpx', '-silent', '-json']
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            input_data = "\n".join(targets).encode()
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(input=input_data),
                    timeout=self.timeout
                )
            except asyncio.TimeoutError:
                try: process.kill()
                except: pass
                return []

            urls = []
            for line in stdout.decode(errors='replace').split('\n'):
                if line.strip():
                    try:
                        data = json.loads(line)
                        if 'url' in data:
                            urls.append(data['url'])
                    except: pass
            return urls
        except Exception as e:
            logger.error(f"httpx failed: {e}")
            return []

    def _parse_nmap(self, output: str) -> Dict:
        """Parse nmap output into structured data"""
        open_ports = []
        services = []
        
        # Simple regex parsing for standard output
        # Matches: 80/tcp open http Apache httpd 2.4.41
        port_regex = re.compile(r'^(\d+)/(tcp|udp)\s+open\s+(\S+)\s*(.*)$')
        
        for line in output.split('\n'):
            line = line.strip()
            match = port_regex.match(line)
            if match:
                port, proto, service, version = match.groups()
                open_ports.append({
                    'port': int(port),
                    'protocol': proto,
                    'service': service,
                    'version': version.strip()
                })
                services.append({'name': service, 'version': version.strip()})
        
        return {
            'success': True,
            'open_ports': open_ports,
            'services': services,
            'raw_output': output
        }
