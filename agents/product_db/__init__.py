"""Product-DB agent package (Sonnet curation + Haiku extraction/dedup)."""
from .agent import EXTRACT_TOOL, SYSTEM_PROMPT, TOOLS, ProductDBAgent

__all__ = ["ProductDBAgent", "SYSTEM_PROMPT", "TOOLS", "EXTRACT_TOOL"]
