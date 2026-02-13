import logging
from typing import Dict, Any
from apex_sentinel.agents.base import BaseAgent
from apex_sentinel.tools.registry import registry

logger = logging.getLogger(__name__)

class PrivilegeEscalationAgent(BaseAgent):
    """
    Checks for privilege escalation vectors (SUID, Kernel exploits, Misconfigs).
    """
    
    def __init__(self, shell_access: bool):
        super().__init__("")
        self.shell_access = shell_access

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
                        "location": "sudoers"
                    })

                # 2. Check SUID Binaries
                suid_res = await shell.execute("find / -perm -4000 -type f 2>/dev/null | head -n 5")
                if suid_res.get("stdout"):
                    findings.append({
                        "type": "Privilege Escalation",
                        "title": "SUID Binaries Found",
                        "severity": "MEDIUM",
                        "description": f"Found SUID binaries: {suid_res['stdout']}",
                        "location": "FileSystem"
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
                        "location": "Kernel"
                    })

        return {
            'phase': 'privilege_escalation',
            'findings': findings
        }
