import logging
import asyncio
import re
import json
from typing import Dict, Any, List, Optional
from pathlib import Path
from apex_sentinel.agents.base import BaseAgent
from apex_sentinel.tools.registry import registry
from apex_sentinel.core.config import settings

logger = logging.getLogger(__name__)

class PrivilegeEscalationAgent(BaseAgent):
    """
    Advanced privilege escalation detection with comprehensive analysis.
    """
    
    def __init__(self, shell_access: bool):
        super().__init__("")
        self.shell_access = shell_access
        self.kernel_exploits = self._load_kernel_exploits()
        self.suid_binaries = self._load_suid_binaries()

    def _load_kernel_exploits(self) -> List[Dict[str, Any]]:
        """Load kernel exploit database"""
        exploits_file = Path(settings.data_dir) / "kernel_exploits.json"
        if exploits_file.exists():
            try:
                with open(str(exploits_file), "r") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load kernel exploits: {e}")
        return []

    def _load_suid_binaries(self) -> List[str]:
        """Load known SUID binaries"""
        suid_file = Path(settings.data_dir) / "suid_binaries.txt"
        if suid_file.exists():
            try:
                with open(str(suid_file), "r") as f:
                    return [line.strip() for line in f if line.strip()]
            except Exception as e:
                logger.error(f"Failed to load SUID binaries: {e}")
        return []

    async def execute(self) -> Dict[str, Any]:
        findings = []
        
        if self.shell_access:
            shell = registry.get("shell")
            if shell:
                # 1. Check Sudo Permissions
                sudo_res = await shell.execute("sudo -l")
                if "NOPASSWD" in sudo_res.get("stdout", ""):
                    findings.append({
                        "type": "Privilege Escalation",
                        "title": "Sudo Misconfiguration",
                        "severity": "CRITICAL",
                        "description": "User can run commands with sudo without a password.",
                        "location": "sudoers",
                        "recommendation": "Restrict sudo access or require password authentication",
                        "cve": "N/A",
                        "exploitability": "High"
                    })

                # 2. Check SUID Binaries
                suid_res = await shell.execute("find / -perm -4000 -type f 2>/dev/null | head -n 20")
                suid_output = suid_res.get("stdout", "")
                if suid_output:
                    for line in suid_output.splitlines():
                        binary = line.strip()
                        if binary in self.suid_binaries:
                            findings.append({
                                "type": "Privilege Escalation",
                                "title": f"SUID Binary: {binary}",
                                "severity": "MEDIUM",
                                "description": f"Known SUID binary found: {binary}",
                                "location": "FileSystem",
                                "recommendation": f"Remove SUID bit from {binary} or restrict access",
                                "cve": "N/A",
                                "exploitability": "Medium"
                            })

                # 3. Check Kernel Version
                uname_res = await shell.execute("uname -r")
                kernel = uname_res.get("stdout", "").strip()
                if kernel:
                    findings.append({
                        "type": "System Info",
                        "title": f"Kernel Version: {kernel}",
                        "severity": "INFO",
                        "description": "Check this kernel version against exploit-db.",
                        "location": "Kernel",
                        "recommendation": "Update kernel to latest stable version",
                        "cve": "N/A",
                        "exploitability": "N/A"
                    })

                # 4. Check for Kernel Exploits
                if self.kernel_exploits:
                    for exploit in self.kernel_exploits:
                        if exploit["version"] in kernel:
                            findings.append({
                                "type": "Privilege Escalation",
                                "title": f"Kernel Exploit: {exploit['name']}",
                                "severity": "CRITICAL",
                                "description": f"Known kernel exploit for version {kernel}: {exploit['description']}",
                                "location": "Kernel",
                                "recommendation": f"Apply patch for {exploit['patch']} or update kernel",
                                "cve": exploit.get("cve", "N/A"),
                                "exploitability": "High"
                            })

                # 5. Check for Writable Sudoers Files
                sudoers_res = await shell.execute("find /etc -name 'sudoers' -writable 2>/dev/null")
                if sudoers_res.get("stdout"):
                    findings.append({
                        "type": "Privilege Escalation",
                        "title": "Writable Sudoers File",
                        "severity": "CRITICAL",
                        "description": "Writable sudoers file found, can escalate privileges",
                        "location": "Configuration",
                        "recommendation": "Restrict permissions on sudoers files",
                        "cve": "N/A",
                        "exploitability": "High"
                    })

                # 6. Check for World-Writable Files in PATH
                path_res = await shell.execute("echo $PATH")
                path = path_res.get("stdout", "").strip()
                if path:
                    for dir_path in path.split(":"):
                        writable_res = await shell.execute(f"find {dir_path} -writable -type f 2>/dev/null | head -5")
                        if writable_res.get("stdout"):
                            findings.append({
                                "type": "Privilege Escalation",
                                "title": "World-Writable Executable",
                                "severity": "MEDIUM",
                                "description": f"World-writable executable found in PATH: {dir_path}",
                                "location": "FileSystem",
                                "recommendation": "Restrict permissions on executables in PATH",
                                "cve": "N/A",
                                "exploitability": "Medium"
                            })

                # 7. Check for Docker Socket Access
                docker_res = await shell.execute("ls -la /var/run/docker.sock 2>/dev/null || echo 'No socket'")
                if "No socket" not in docker_res.get("stdout", ""):
                    findings.append({
                        "type": "Privilege Escalation",
                        "title": "Docker Socket Access",
                        "severity": "HIGH",
                        "description": "Docker socket accessible, can lead to root access",
                        "location": "Container",
                        "recommendation": "Restrict access to Docker socket",
                        "cve": "N/A",
                        "exploitability": "High"
                    })

        return {
            'phase': 'privilege_escalation',
            'findings': findings,
            'summary': self._generate_summary(findings)
        }

    def _generate_summary(self, findings: List[Dict[str, Any]]) -> str:
        """Generate summary of findings"""
        critical = sum(1 for f in findings if f.get("severity") == "CRITICAL")
        high = sum(1 for f in findings if f.get("severity") == "HIGH")
        medium = sum(1 for f in findings if f.get("severity") == "MEDIUM")

        summary = f"Privilege Escalation Analysis Complete\n"
        summary += f"Critical: {critical}, High: {high}, Medium: {medium}\n"
        summary += "Recommendations:\n"

        for finding in findings:
            if finding.get("recommendation"):
                summary += f"- {finding['recommendation']}\n"

        return summary
