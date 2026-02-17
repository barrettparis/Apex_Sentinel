"""
Apex Sentinel AI - Production Grade
Uses constraint-based prompts that actually work.
"""

from .production_analyzer import ProductionVulnerabilityAnalyzer, get_analyzer
from .production_prompts import (
    VULNERABILITY_REPORT_GENERATOR,
    WEB_VULNERABILITY_SCANNER,
    NETWORK_VULNERABILITY_SCANNER,
)

__all__ = [
    'ProductionVulnerabilityAnalyzer',
    'get_analyzer',
    'VULNERABILITY_REPORT_GENERATOR',
    'WEB_VULNERABILITY_SCANNER',
    'NETWORK_VULNERABILITY_SCANNER',
]
