"""Learning Brain package (Opus 4.8 reasoner over the LinUCB bandit + Feast).

Haiku extracts the context vector, Sonnet writes variants, Opus explains arms
and decides cold-start prior transfer. The bandit math stays in brain/bandit.py.
"""
from .agent import ARMS, D, LearningBrain, N_ARMS, SYSTEM_PROMPT, TOOLS

__all__ = ["ARMS", "D", "LearningBrain", "N_ARMS", "SYSTEM_PROMPT", "TOOLS"]
