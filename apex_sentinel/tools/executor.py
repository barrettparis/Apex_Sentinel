import asyncio
import logging
import json
import shutil
import re
from typing import Dict, List, Optional
from apex_sentinel.core.config import settings

logger = logging.getLogger(__name__)

class ToolExecutor:
    """
    Safely executes external tools with:
    - Timeout handling
    - Error recovery
    - Output parsing
    - Resource cleanup
    - Dynamic argument parsing from Registry
    """
    
    def __init__(self, timeout: int = 300):
        self.timeout = timeout
        self.registry = self._load_registry()

    def _load_registry(self) -> Dict:
        """Load the tool registry to access argument schemas"""
        registry_path = settings.data_dir / "tools_registry.json"
        if registry_path.exists():
            try:
                return json.loads(registry_path.read_text())
            except Exception as e:
                logger.error(f"Failed to load tool registry: {e}")
        return {}

    def _build_cmd_from_registry(self, tool_name: str, target: str, **overrides) -> List[str]:
        """Construct command list based on registry defaults"""
        tool_meta = self.registry.get(tool_name)
        if not tool_meta or 'arguments' not in tool_meta:
            return []

        cmd = [tool_meta.get('executable', tool_name)]
        end_args = []

        for arg in tool_meta['arguments']:
            flag = arg.get('flag')
            default = arg.get('default')
            arg_type = arg.get('type')
            
            # Check if we have an override value, else use default
            value = overrides.get(flag, default)
            
            # Skip if no value
            if value is None or value is False:
                continue

            # Handle Target injection
            if arg_type == 'target':
                value = target

            # Build part
            if arg.get('position') == 'end':
                if flag and not flag.startswith('-'):
                    end_args.append(str(value))
                else:
                    if flag: end_args.append(flag)
                    end_args.append(str(value))
            else:
                if arg_type == 'bool':
                    if value is True:
                        cmd.append(flag)
                else:
                    if flag: cmd.append(flag)
                    cmd.append(str(value))

        return cmd + end_args

    async def run_nmap(self, target: str, options: str = None) -> Dict:
        """Execute nmap with full error handling"""
        if not shutil.which("nmap"):
            return {'success': False, 'error': 'nmap binary not found'}

        try:
            # Try to build from registry if no specific options passed
            cmd = []
            if not options and "nmap" in self.registry:
                cmd = self._build_cmd_from_registry("nmap", target)
            
            # Fallback or manual options
            if not cmd:
                opts = options or "-sV -sC -A --open"
                cmd = ["nmap"] + opts.split() + [target]
            
            logger.info(f"Executing Nmap: {' '.join(cmd)}")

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
            cmd = []
            if "nuclei" in self.registry:
                # Override templates dir if provided
                overrides = {}
                if templates_dir:
                    overrides['-t'] = templates_dir
                cmd = self._build_cmd_from_registry("nuclei", target, **overrides)
            
            if not cmd:
                cmd = ['nuclei', '-u', target, '-json', '-timeout', '10']
                if templates_dir:
                    cmd.extend(['-t', templates_dir])

            logger.info(f"Executing Nuclei: {' '.join(cmd)}")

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
            cmd = []
            if "subfinder" in self.registry:
                cmd = self._build_cmd_from_registry("subfinder", target)
            
            if not cmd:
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
