"""Persistence bridge between the in-memory bandit and Postgres.

Loads/saves LinUCB state (bandit_state) per (category, arm) and reads/writes
transferable priors (learned_priors). Keeps the math in bandit.py pure; this
module is the only place that touches the DB.
"""
from __future__ import annotations

import json
from typing import Any

import numpy as np

from .bandit import ArmState


def load_arm_state(db: Any, category_id: int, arm_id: int, d: int) -> ArmState:
    cur = db.execute(
        "SELECT a_matrix, b_vector, pulls, reward_sum FROM bandit_state "
        "WHERE category_id=%s AND arm_id=%s",
        (category_id, arm_id),
    )
    row = cur.fetchone()
    if not row:
        return ArmState(d=d)
    A = np.array(json.loads(row[0]) if isinstance(row[0], str) else row[0])
    b = np.array(json.loads(row[1]) if isinstance(row[1], str) else row[1])
    return ArmState(d=d, A=A, b=b, pulls=row[2], reward_sum=float(row[3]))


def save_arm_state(db: Any, category_id: int, arm_id: int, state: ArmState) -> None:
    db.execute(
        "INSERT INTO bandit_state(category_id, arm_id, a_matrix, b_vector, pulls, reward_sum) "
        "VALUES (%s,%s,%s,%s,%s,%s) "
        "ON CONFLICT (category_id, arm_id) DO UPDATE SET "
        "a_matrix=EXCLUDED.a_matrix, b_vector=EXCLUDED.b_vector, "
        "pulls=EXCLUDED.pulls, reward_sum=EXCLUDED.reward_sum, updated_at=now()",
        (
            category_id,
            arm_id,
            json.dumps(state.A.tolist()),
            json.dumps(state.b.tolist()),
            state.pulls,
            float(state.reward_sum),
        ),
    )


def upsert_prior(db: Any, category_id: int, arm_id: int, mean: float,
                 var: float, sample_size: int, note: str | None) -> None:
    db.execute(
        "INSERT INTO learned_priors(category_id, arm_id, prior_mean, prior_var, sample_size, note) "
        "VALUES (%s,%s,%s,%s,%s,%s) "
        "ON CONFLICT (category_id, arm_id) DO UPDATE SET "
        "prior_mean=EXCLUDED.prior_mean, prior_var=EXCLUDED.prior_var, "
        "sample_size=EXCLUDED.sample_size, note=EXCLUDED.note, updated_at=now()",
        (category_id, arm_id, mean, var, sample_size, note),
    )
