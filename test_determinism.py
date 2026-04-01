"""Test determinism: same seed produces same scores."""
import sys
sys.path.insert(0, '.')
from server.traffic_environment import TrafficEnvironment
from models import TrafficAction

def run_episode(task_name, seed):
    env = TrafficEnvironment()
    obs = env.reset(seed=seed, task_name=task_name)
    while not obs.done:
        if obs.pending_violations:
            v = obs.pending_violations[0]
            obs = env.step(TrafficAction(action_type="flag_violation", parameters={"violation_id": v["violation_id"]}))
        elif obs.active_incidents:
            inc = obs.active_incidents[0]
            if not inc.get("emergency_dispatched"):
                obs = env.step(TrafficAction(action_type="dispatch_emergency", target_intersection=inc["location"], parameters={"unit_type": "ambulance"}))
            else:
                obs = env.step(TrafficAction(action_type="noop"))
        else:
            obs = env.step(TrafficAction(action_type="noop"))
    return env._state.score

tasks = [
    ("violation_detection", 42),
    ("traffic_management", 123),
    ("multi_incident_response", 456),
]

print("=== DETERMINISM TEST ===")
all_pass = True
for task, seed in tasks:
    s1 = run_episode(task, seed)
    s2 = run_episode(task, seed)
    match = "PASS" if s1 == s2 else "FAIL"
    if s1 != s2:
        all_pass = False
    print(f"  {task}: Run1={s1:.4f} Run2={s2:.4f} [{match}]")

print()
if all_pass:
    print("DETERMINISM: ALL TASKS PASS ✓")
else:
    print("DETERMINISM: SOME TASKS FAILED ✗")
