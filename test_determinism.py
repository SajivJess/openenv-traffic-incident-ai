"""Determinism tests: identical seeds must yield identical task scores."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models import TrafficAction
from server.traffic_environment import TrafficEnvironment


def _run_episode(task_name: str, seed: int) -> float:
    env = TrafficEnvironment()
    obs = env.reset(seed=seed, task_name=task_name)
    while not obs.done:
        if obs.pending_violations:
            v = obs.pending_violations[0]
            obs = env.step(
                TrafficAction(
                    action_type="flag_violation",
                    parameters={"violation_id": v["violation_id"]},
                )
            )
        elif obs.active_incidents:
            inc = obs.active_incidents[0]
            if not inc.get("emergency_dispatched"):
                obs = env.step(
                    TrafficAction(
                        action_type="dispatch_emergency",
                        target_intersection=inc["location"],
                        parameters={"unit_type": "ambulance"},
                    )
                )
            else:
                obs = env.step(TrafficAction(action_type="noop"))
        else:
            obs = env.step(TrafficAction(action_type="noop"))
    return env.state.score


def test_determinism():
    cases = [
        ("violation_detection", 42),
        ("traffic_management", 123),
        ("multi_incident_response", 456),
    ]
    for task_name, seed in cases:
        s1 = _run_episode(task_name, seed)
        s2 = _run_episode(task_name, seed)
        assert s1 == s2, f"Determinism failed for {task_name}: {s1} != {s2}"
        print(f"[PASS] {task_name} (seed={seed}): Run1={s1:.4f}, Run2={s2:.4f}")


if __name__ == "__main__":
    test_determinism()
    print("DETERMINISM: ALL TASKS PASS")
