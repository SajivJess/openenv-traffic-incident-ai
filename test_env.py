"""Quick smoke test for the CityGrid environment."""
import sys
sys.path.insert(0, '.')

from server.traffic_environment import TrafficEnvironment
from models import TrafficAction
from server.tasks import list_tasks

env = TrafficEnvironment()

# Test 1: Reset with easy task
print("=== TEST 1: Reset (violation_detection) ===")
obs = env.reset(seed=42, task_name="violation_detection")
print(f"Done: {obs.done}")
print(f"Reward: {obs.reward}")
print(f"Grid size: {len(obs.grid_state)}x{len(obs.grid_state[0])}")
print(f"Task: {obs.task_name}")
print(f"Message: {obs.message[:200]}")
print()

# Test 2: Step with noop
print("=== TEST 2: Step (noop) ===")
obs2 = env.step(TrafficAction(action_type="noop"))
print(f"Done: {obs2.done}")
print(f"Reward: {obs2.reward}")
print(f"Violations: {len(obs2.pending_violations)}")
print()

# Test 3: Step a few times and flag violations
print("=== TEST 3: Flag violation ===")
for i in range(5):
    obs3 = env.step(TrafficAction(action_type="noop"))
    if obs3.pending_violations:
        v = obs3.pending_violations[0]
        print(f"Found violation: {v['violation_id']} ({v['violation_type']}) at {v['location']}")
        obs4 = env.step(TrafficAction(
            action_type="flag_violation",
            parameters={"violation_id": v["violation_id"]}
        ))
        print(f"Flag result: {obs4.message[:200]}")
        break
print()

# Test 4: Change signal
print("=== TEST 4: Change signal ===")
obs5 = env.step(TrafficAction(
    action_type="change_signal",
    target_intersection=[1, 2],
    parameters={"phase": "EW_GREEN"}
))
print(f"Signal change result: {obs5.message[:200]}")
print()

# Test 5: Run full easy task episode
print("=== TEST 5: Full episode (violation_detection) ===")
env2 = TrafficEnvironment()
obs = env2.reset(seed=42, task_name="violation_detection")
step = 0
while not obs.done:
    step += 1
    # Simple strategy: flag any violations we see
    if obs.pending_violations:
        v = obs.pending_violations[0]
        obs = env2.step(TrafficAction(
            action_type="flag_violation",
            parameters={"violation_id": v["violation_id"]}
        ))
    else:
        obs = env2.step(TrafficAction(action_type="noop"))
print(f"Episode done in {step} steps")
print(f"Final score: {env2._state.score}")
print(f"Final reward: {obs.reward}")
print()

# Test 6: Run medium task
print("=== TEST 6: Full episode (traffic_management) ===")
env3 = TrafficEnvironment()
obs = env3.reset(seed=123, task_name="traffic_management")
step = 0
while not obs.done:
    step += 1
    # Simple strategy: dispatch to incidents, manage signals
    if obs.active_incidents:
        inc = obs.active_incidents[0]
        if not inc.get("emergency_dispatched"):
            obs = env3.step(TrafficAction(
                action_type="dispatch_emergency",
                target_intersection=inc["location"],
                parameters={"unit_type": "ambulance"}
            ))
            continue
    obs = env3.step(TrafficAction(action_type="noop"))
print(f"Episode done in {step} steps")
print(f"Final score: {env3._state.score}")
print()

# Test 7: Run hard task
print("=== TEST 7: Full episode (multi_incident_response) ===")
env4 = TrafficEnvironment()
obs = env4.reset(seed=456, task_name="multi_incident_response")
step = 0
while not obs.done:
    step += 1
    if obs.pending_violations:
        v = obs.pending_violations[0]
        obs = env4.step(TrafficAction(
            action_type="flag_violation",
            parameters={"violation_id": v["violation_id"]}
        ))
    elif obs.active_incidents:
        inc = obs.active_incidents[0]
        if not inc.get("emergency_dispatched"):
            obs = env4.step(TrafficAction(
                action_type="dispatch_emergency",
                target_intersection=inc["location"],
                parameters={"unit_type": "ambulance"}
            ))
        else:
            obs = env4.step(TrafficAction(action_type="noop"))
    else:
        obs = env4.step(TrafficAction(action_type="noop"))
print(f"Episode done in {step} steps")
print(f"Final score: {env4._state.score}")
print()

# List all tasks
print("=== ALL TASKS ===")
for t in list_tasks():
    print(f"  {t['name']} ({t['difficulty']}): {t['max_steps']} steps")

print()
print("=" * 50)
print("ALL TESTS PASSED!")
print("=" * 50)
