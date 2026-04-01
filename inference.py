"""
Inference Script — CityGrid Traffic Incident Response Environment
=================================================================

MANDATORY CONFIGURATION:
    API_BASE_URL   The API endpoint for the LLM (e.g., https://router.huggingface.co/v1)
    MODEL_NAME     The model identifier to use for inference
    HF_TOKEN       Your Hugging Face / API key

This script runs a baseline LLM agent against all 3 tasks in the
CityGrid Traffic Incident Response Environment and produces
reproducible scores.

Usage:
    export API_BASE_URL="https://router.huggingface.co/v1"
    export MODEL_NAME="Qwen/Qwen2.5-72B-Instruct"
    export HF_TOKEN="hf_..."
    python inference.py
"""

import json
import os
import re
import sys
import time
import textwrap
from typing import Any, Dict, List, Optional

from openai import OpenAI

# ── Import environment directly (no server needed) ───────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from server.traffic_environment import TrafficEnvironment
from models import TrafficAction

# ── Configuration ────────────────────────────────────────────────

API_BASE_URL = os.getenv("API_BASE_URL", "https://router.huggingface.co/v1")
API_KEY = os.getenv("HF_TOKEN") or os.getenv("API_KEY", "")
MODEL_NAME = os.getenv("MODEL_NAME", "Qwen/Qwen2.5-72B-Instruct")

TEMPERATURE = 0.1
MAX_TOKENS = 500

# Tasks to evaluate
TASKS = [
    {"name": "violation_detection", "seed": 42},
    {"name": "traffic_management", "seed": 123},
    {"name": "multi_incident_response", "seed": 456},
]

# ── System Prompt ────────────────────────────────────────────────

SYSTEM_PROMPT = textwrap.dedent("""
You are a Traffic Operations Center AI controller managing a 4x4 intersection grid.

PRIORITY HIERARCHY (highest to lowest):
1. SAFETY: Never set ALL_GREEN (causes collisions). Prefer ALL_RED if unsure.
2. EMERGENCY RESPONSE: Dispatch units to accidents immediately.
3. VIOLATION DETECTION: Flag violations before they expire.
4. TRAFFIC FLOW: Optimize signals to maximize throughput and minimize wait times.

AVAILABLE ACTIONS (respond with EXACTLY one valid JSON object):

1. Change signal phase:
   {"action_type": "change_signal", "target_intersection": [row, col], "parameters": {"phase": "NS_GREEN|EW_GREEN|ALL_RED"}}

2. Adjust signal timing:
   {"action_type": "adjust_timing", "target_intersection": [row, col], "parameters": {"duration": 10-60}}

3. Dispatch emergency:
   {"action_type": "dispatch_emergency", "target_intersection": [row, col], "parameters": {"unit_type": "ambulance|tow_truck|fire_truck"}}

4. Reroute traffic:
   {"action_type": "reroute_traffic", "target_intersection": [row, col], "parameters": {"direction": "north|south|east|west"}}

5. Flag a violation:
   {"action_type": "flag_violation", "parameters": {"violation_id": "VIO-XXX"}}

6. Clear a resolved incident:
   {"action_type": "clear_incident", "target_intersection": [row, col]}

7. Do nothing:
   {"action_type": "noop"}

RULES:
- Respond with ONLY the JSON object. No explanations.
- Signals have a 3-tick cooldown after changes.
- Violations expire — flag them quickly using their violation_id.
- Dispatch emergency vehicles to accident locations ASAP.
- Queue lengths of -1 mean the sensor is offline — use adjacent data.
""").strip()


# ── Helper Functions ─────────────────────────────────────────────

def summarize_observation(obs_dict: dict) -> str:
    """Convert the observation into a compact text summary for the LLM."""
    lines = []
    lines.append(f"=== Step {obs_dict.get('time_step', '?')} | Task: {obs_dict.get('task_name', '?')} ===")
    lines.append(f"Message: {obs_dict.get('message', '')}")

    # Grid summary — only show intersections with notable activity
    grid = obs_dict.get("grid_state", [])
    notable = []
    for row_data in grid:
        for ix in row_data:
            ns_q = ix.get("ns_queue_length", 0)
            ew_q = ix.get("ew_queue_length", 0)
            blocked = ix.get("is_blocked", False)
            sensor = ix.get("sensor_online", True)
            if ns_q > 3 or ew_q > 3 or blocked or not sensor:
                notable.append(
                    f"  [{ix['row']},{ix['col']}] Phase:{ix['signal_phase']} "
                    f"NS_Q:{ns_q} EW_Q:{ew_q} "
                    f"{'BLOCKED' if blocked else ''} "
                    f"{'SENSOR_OFF' if not sensor else ''} "
                    f"Cooldown:{ix.get('signal_cooldown', 0)}"
                )
    if notable:
        lines.append("Notable Intersections:")
        lines.extend(notable)
    else:
        lines.append("All intersections normal.")

    # Active incidents
    incidents = obs_dict.get("active_incidents", [])
    if incidents:
        lines.append(f"Active Incidents ({len(incidents)}):")
        for inc in incidents:
            lines.append(
                f"  {inc['incident_id']} {inc['incident_type']} ({inc['severity']}) "
                f"at {inc['location']} | Dispatched: {inc['emergency_dispatched']} "
                f"ETA: {inc['emergency_eta']} | Escalation: {inc.get('escalation_level', 0)}"
            )

    # Pending violations
    violations = obs_dict.get("pending_violations", [])
    if violations:
        lines.append(f"Pending Violations ({len(violations)}):")
        for v in violations:
            lines.append(
                f"  {v['violation_id']} {v['violation_type']} at {v['location']} "
                f"(expires step {v['expires_at']})"
            )

    # Emergency vehicles
    evs = obs_dict.get("emergency_vehicles", [])
    if evs:
        lines.append(f"Emergency Vehicles ({len(evs)}):")
        for ev in evs:
            lines.append(
                f"  {ev['unit_id']} {ev['unit_type']} "
                f"at {ev['current_location']} → {ev['destination']} ETA:{ev['eta']}"
            )

    # Metrics
    metrics = obs_dict.get("global_metrics", {})
    if metrics:
        lines.append(
            f"Metrics: Throughput={metrics.get('total_throughput', 0)} "
            f"AvgWait={metrics.get('avg_wait_time', 0):.1f} "
            f"Waiting={metrics.get('total_waiting_vehicles', 0)} "
            f"Congestion={metrics.get('congestion_ratio', 0):.2f} "
            f"Collisions={metrics.get('collisions', 0)}"
        )

    return "\n".join(lines)


def parse_action_json(response_text: str) -> dict:
    """Extract a JSON action from the LLM's response."""
    if not response_text:
        return {"action_type": "noop"}

    # Try to find JSON in the response
    # First, try the whole response
    text = response_text.strip()

    # Remove markdown code fences if present
    if text.startswith("```"):
        lines = text.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines).strip()

    # Try to parse the extracted text as JSON
    try:
        action = json.loads(text)
        if isinstance(action, dict) and "action_type" in action:
            return action
    except json.JSONDecodeError:
        pass

    # Try to find JSON object in the text
    match = re.search(r'\{[^{}]*"action_type"[^{}]*\}', text)
    if match:
        try:
            action = json.loads(match.group())
            return action
        except json.JSONDecodeError:
            pass

    # Try a more permissive JSON search
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            action = json.loads(match.group())
            if isinstance(action, dict) and "action_type" in action:
                return action
        except json.JSONDecodeError:
            pass

    return {"action_type": "noop"}


def run_task(
    client: OpenAI,
    env: TrafficEnvironment,
    task_name: str,
    seed: int,
) -> dict:
    """Run a single task and return results."""
    print(f"\n{'='*60}")
    print(f"Running task: {task_name} (seed={seed})")
    print(f"{'='*60}")

    # Reset environment
    obs = env.reset(seed=seed, task_name=task_name)
    obs_dict = obs.model_dump()

    step = 0
    total_reward = 0.0
    history: List[str] = []

    while not obs_dict.get("done", False):
        step += 1

        # Build prompt
        obs_summary = summarize_observation(obs_dict)

        # Include last 3 history entries for context
        history_text = "\n".join(history[-3:]) if history else "None"

        user_prompt = (
            f"Previous actions:\n{history_text}\n\n"
            f"Current observation:\n{obs_summary}\n\n"
            f"Respond with ONE JSON action:"
        )

        # Call LLM
        try:
            completion = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
                stream=False,
            )
            response_text = completion.choices[0].message.content or ""
        except Exception as exc:
            print(f"  LLM call failed: {exc}")
            response_text = '{"action_type": "noop"}'

        # Parse action
        action_dict = parse_action_json(response_text)
        action_type = action_dict.get("action_type", "noop")

        # Execute in environment
        action = TrafficAction(
            action_type=action_dict.get("action_type", "noop"),
            target_intersection=action_dict.get("target_intersection"),
            parameters=action_dict.get("parameters", {}),
        )

        obs = env.step(action)
        obs_dict = obs.model_dump()

        reward = obs_dict.get("reward", 0.0) or 0.0
        total_reward += reward
        done = obs_dict.get("done", False)

        # Log
        history.append(f"Step {step}: {action_type} → reward={reward:+.3f}")
        print(f"  Step {step}: {json.dumps(action_dict)} → reward={reward:+.3f} done={done}")

    # Get final score from the task grader
    final_score = env._state.score
    print(f"\nTask '{task_name}' complete!")
    print(f"  Steps taken: {step}")
    print(f"  Cumulative reward: {total_reward:.4f}")
    print(f"  Final grader score: {final_score:.4f}")

    return {
        "task": task_name,
        "seed": seed,
        "steps": step,
        "cumulative_reward": round(total_reward, 4),
        "grader_score": round(final_score, 4),
    }


def main():
    """Run inference across all tasks and report scores."""
    print("=" * 60)
    print("CityGrid Traffic Incident Response — Baseline Inference")
    print("=" * 60)
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Model: {MODEL_NAME}")
    print(f"Tasks: {[t['name'] for t in TASKS]}")

    if not API_KEY:
        print("\nWARNING: No API key found. Set HF_TOKEN or API_KEY env variable.")
        print("Running with empty key — LLM calls may fail.\n")

    # Initialize OpenAI client
    client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY)

    # Initialize environment locally (no server needed for inference)
    env = TrafficEnvironment()

    results = []
    start_time = time.time()

    for task_config in TASKS:
        task_result = run_task(
            client=client,
            env=env,
            task_name=task_config["name"],
            seed=task_config["seed"],
        )
        results.append(task_result)

    elapsed = time.time() - start_time

    # Print summary
    print("\n" + "=" * 60)
    print("RESULTS SUMMARY")
    print("=" * 60)
    print(f"{'Task':<30} {'Score':>8} {'Reward':>10} {'Steps':>6}")
    print("-" * 60)
    for r in results:
        print(
            f"{r['task']:<30} {r['grader_score']:>8.4f} "
            f"{r['cumulative_reward']:>10.4f} {r['steps']:>6}"
        )
    print("-" * 60)
    avg_score = sum(r["grader_score"] for r in results) / len(results)
    print(f"{'Average Score':<30} {avg_score:>8.4f}")
    print(f"\nTotal inference time: {elapsed:.1f}s")
    print(f"Model: {MODEL_NAME}")

    # Save results to file
    results_output = {
        "model": MODEL_NAME,
        "api_base_url": API_BASE_URL,
        "total_time_seconds": round(elapsed, 2),
        "average_score": round(avg_score, 4),
        "tasks": results,
    }
    with open("inference_results.json", "w") as f:
        json.dump(results_output, f, indent=2)
    print(f"\nResults saved to inference_results.json")


if __name__ == "__main__":
    main()
