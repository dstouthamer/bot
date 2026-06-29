"""Compliance agent package (Sonnet 4.6 verdicts + Haiku 4.5 pre-screen).

Enforces EU VAT/OSS/IOSS, GPSR, GDPR, and ad-policy. Ad variants publish only
when compliance_state == 'approved'.
"""
from .agent import ComplianceAgent, DIMENSIONS, SYSTEM_PROMPT, TOOLS, VERDICTS

__all__ = ["ComplianceAgent", "DIMENSIONS", "SYSTEM_PROMPT", "TOOLS", "VERDICTS"]
