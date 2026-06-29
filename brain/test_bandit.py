"""Smoke tests for the contextual bandit. Run: pytest brain/test_bandit.py"""
import numpy as np

from brain.bandit import ContextualBandit, clip_reward


def test_bandit_learns_best_arm():
    # arm 1 is genuinely better; the bandit should converge to pulling it most.
    d = 3
    bandit = ContextualBandit(n_arms=3, d=d, alpha=0.5, seed=42)
    rng = np.random.default_rng(0)
    true_reward = [0.2, 0.8, 0.4]
    counts = [0, 0, 0]
    x = np.array([1.0, 0.5, -0.2])
    for _ in range(400):
        a = bandit.select(x, strategy="ucb")
        counts[a] += 1
        r = true_reward[a] + rng.normal(0, 0.05)
        bandit.update(a, x, max(0.0, min(1.0, r)))
    assert counts[1] == max(counts), counts


def test_prior_transfer_warm_starts():
    d = 3
    x = np.array([1.0, 0.0, 0.0])
    bandit = ContextualBandit(n_arms=2, d=d, seed=1)
    # transfer a strong prior that arm 0 ~ 0.9 in this category
    bandit.arms[0].seed_prior(prior_mean=0.9, strength=20.0, x_ref=x)
    est = bandit.estimates(x)
    assert est[0]["mean"] > est[1]["mean"]


def test_clip_reward_monotonic():
    assert clip_reward(0) == 0.0
    assert clip_reward(4.0, target_roas=4.0) == 0.5
    assert clip_reward(100.0) == 1.0
