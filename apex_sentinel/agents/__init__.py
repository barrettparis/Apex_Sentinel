"""
Agents package.

Keep this module import-light: importing a submodule like `apex_sentinel.agents.recon`
first imports this package, so we must not eagerly import optional/heavy agent
implementations (which may pull in optional LLM provider dependencies).
"""

__all__ = []
