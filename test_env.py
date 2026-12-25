"""Smoke tests for the CityGrid Traffic Incident Response Environment."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models import TrafficAction
from server.tasks import list_tasks
from server.traffic_environment import TrafficEnvironment


def test_smoke_and_tasks():
    env = TrafficEnvironment()

    # 1. Reset easy task
    obs = env.reset(seed=42, task_name="violation_detection")
    assert obs.done is False
    assert obs.task_name == "violation_detection"
    assert len(obs.grid_state) == 4 and len(obs.grid_state[0]) == 4

    # 2. Step noop
    obs = env.step(TrafficAction(action_type="noop"))
    assert obs.done is False

    # 3. Run full episodes across all three benchmark tasks
    for task_name, seed in [
        ("violation_detection", 42),
        ("traffic_management", 123),
        ("multi_incident_response", 456),
    ]:
        task_env = TrafficEnvironment()
        obs = task_env.reset(seed=seed, task_name=task_name)
        steps = 0
        while not obs.done:
            steps += 1
            if obs.pending_violations:
                v = obs.pending_violations[0]
                obs = task_env.step(
                    TrafficAction(
                        action_type="flag_violation",
                        parameters={"violation_id": v["violation_id"]},
                    )
                )
            elif obs.active_incidents:
                inc = obs.active_incidents[0]
                if not inc.get("emergency_dispatched"):
                    obs = task_env.step(
                        TrafficAction(
                            action_type="dispatch_emergency",
                            target_intersection=inc["location"],
                            parameters={"unit_type": "ambulance"},
                        )
                    )
                else:
                    obs = task_env.step(TrafficAction(action_type="noop"))
            else:
                obs = task_env.step(TrafficAction(action_type="noop"))
        assert obs.done is True
        assert 0.0 < task_env.state.score < 1.0
        print(f"[PASS] {task_name} (seed={seed}): steps={steps}, score={task_env.state.score:.4f}")

    tasks = list_tasks()
    assert len(tasks) == 3


if __name__ == "__main__":
    test_smoke_and_tasks()
    print("ALL SMOKE TESTS PASSED!")
