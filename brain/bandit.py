"""Contextual bandit for channel / ad-type / angle selection.

Algorithm: LinUCB (disjoint) with optional Thompson sampling. Each *arm* is a
(channel, ad_type, angle) combination. The *context* x is a feature vector for
the product/category/time (served by Feast in production; any numeric vector
works here). The reward is a normalised business signal — typically ROAS or
profit-per-impression clipped to [0, 1].

The math is self-contained and dependency-light (numpy only) so it is unit
testable without the rest of the stack. Claude (Opus) does NOT replace this
math — it reasons *about* the resulting estimates: explains why an arm wins,
proposes new arms to test, and decides when a category's learned prior is
strong enough to transfer to a brand-new product (cold start).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class ArmState:
    """LinUCB sufficient statistics for one arm in one category context."""

    d: int
    A: np.ndarray = field(default=None)  # type: ignore
    b: np.ndarray = field(default=None)  # type: ignore
    pulls: int = 0
    reward_sum: float = 0.0

    def __post_init__(self) -> None:
        if self.A is None:
            self.A = np.identity(self.d)
        if self.b is None:
            self.b = np.zeros(self.d)

    def theta(self) -> np.ndarray:
        return np.linalg.solve(self.A, self.b)

    def ucb(self, x: np.ndarray, alpha: float) -> float:
        A_inv = np.linalg.inv(self.A)
        mean = float(self.theta() @ x)
        bonus = alpha * float(np.sqrt(x @ A_inv @ x))
        return mean + bonus

    def sample(self, x: np.ndarray, rng: np.random.Generator) -> float:
        """Thompson draw of the expected reward for context x."""
        A_inv = np.linalg.inv(self.A)
        theta = A_inv @ self.b
        # posterior covariance ~ A_inv (unit noise); sample a weight vector
        w = rng.multivariate_normal(theta, A_inv)
        return float(w @ x)

    def update(self, x: np.ndarray, reward: float) -> None:
        self.A += np.outer(x, x)
        self.b += reward * x
        self.pulls += 1
        self.reward_sum += reward

    # --- prior transfer (cold start) --------------------------------------
    def seed_prior(self, prior_mean: float, strength: float, x_ref: np.ndarray) -> None:
        """Warm-start this arm from a category-level prior.

        `strength` acts like a number of pseudo-observations of `prior_mean`
        along the reference context direction `x_ref`. Lets a new product
        inherit what we already learned for its category instead of exploring
        from scratch.
        """
        xr = x_ref / (np.linalg.norm(x_ref) + 1e-9)
        self.A += strength * np.outer(xr, xr)
        self.b += strength * prior_mean * xr


class ContextualBandit:
    """A set of arms evaluated under shared contexts for one category."""

    def __init__(self, n_arms: int, d: int, alpha: float = 1.0, seed: int = 0):
        self.alpha = alpha
        self.arms = [ArmState(d=d) for _ in range(n_arms)]
        self._rng = np.random.default_rng(seed)

    def select(self, x: np.ndarray, strategy: str = "ucb") -> int:
        x = np.asarray(x, dtype=float)
        if strategy == "thompson":
            scores = [a.sample(x, self._rng) for a in self.arms]
        else:
            scores = [a.ucb(x, self.alpha) for a in self.arms]
        return int(np.argmax(scores))

    def update(self, arm: int, x: np.ndarray, reward: float) -> None:
        self.arms[arm].update(np.asarray(x, dtype=float), float(reward))

    def estimates(self, x: np.ndarray) -> list[dict]:
        """Per-arm point estimate + uncertainty — handed to Claude to explain."""
        x = np.asarray(x, dtype=float)
        out = []
        for i, a in enumerate(self.arms):
            A_inv = np.linalg.inv(a.A)
            out.append(
                {
                    "arm": i,
                    "mean": float(a.theta() @ x),
                    "uncertainty": float(np.sqrt(x @ A_inv @ x)),
                    "pulls": a.pulls,
                    "avg_reward": (a.reward_sum / a.pulls) if a.pulls else 0.0,
                }
            )
        return out


def clip_reward(roas: float, target_roas: float = 4.0) -> float:
    """Map ROAS to a [0,1] reward. ROAS == target -> 0.5; saturates at 1.0."""
    if roas <= 0:
        return 0.0
    return float(min(1.0, roas / (2.0 * target_roas)))
