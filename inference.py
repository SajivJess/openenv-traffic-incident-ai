"""
Baseline Inference Script — CityGrid Traffic Incident Response Environment
===========================================================================

REQUIRED CONFIGURATION (set via environment variables):
    API_BASE_URL   The API endpoint for the LLM service
    MODEL_NAME     The model identifier to use (e.g., Qwen/Qwen2.5-72B-Instruct)
    HF_TOKEN       Your Hugging Face API token (or use OPENAI_API_KEY)

USAGE:
    export API_BASE_URL="https://router.huggingface.co/v1"
    export MODEL_NAME="Qwen/Qwen2.5-72B-Instruct"
    export HF_TOKEN="hf_..."
    
    # Single task evaluation
    python inference.py
    
    # Multi-seed robustness evaluation
    python inference.py --multi-seed --seeds "42,7,21,100,123"

This script:
1. Submits the environment state to an LLM via OpenAI API client
2. Executes the action returned by the model
3. Emits structured logs for automated validation
4. Produces reproducible baseline scores across multiple seeds/tasks
"""

import asyncio
import json
import os
import re
import sys
import time
import textwrap
import argparse
import statistics
import csv
from typing import Any, Dict, List, Optional, Tuple

from openai import OpenAI

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── Import environment ───────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from .server.traffic_environment import TrafficEnvironment
    from .models import TrafficAction
except ImportError:
    from server.traffic_environment import TrafficEnvironment
    from models import TrafficAction

# ── Configuration ────────────────────────────────────────────────

API_BASE_URL = os.getenv("API_BASE_URL", "https://router.huggingface.co/v1")
API_KEY = os.getenv("HF_TOKEN") or os.getenv("OPENAI_API_KEY", "")
MODEL_NAME = os.getenv("MODEL_NAME", "Qwen/Qwen2.5-72B-Instruct")

TEMPERATURE = 0.1
MAX_TOKENS = 500
MAX_STEPS_SAFETY = 150  # Safety limit to prevent runaway loops
SCORE_EPS = 1e-4


def clamp_open_unit_interval(score: float) -> float:
    """Clamp score to strict (0, 1) interval expected by validator."""
    return min(max(float(score), SCORE_EPS), 1.0 - SCORE_EPS)

# Tasks to evaluate
TASKS = [
    "violation_detection",
    "traffic_management",
    "multi_incident_response",
]

VALID_ACTION_TYPES = {
    "change_signal",
    "adjust_timing",
    "dispatch_emergency",
    "reroute_traffic",
    "flag_violation",
    "clear_incident",
    "noop",
}

# ── Structured Logging Functions ─────────────────────────────────

def log_start(task: str, env_name: str, model: str) -> None:
    """Log start of task evaluation."""
    print(f"[START] task={task} env={env_name} model={model}", flush=True)


def log_step(
    step: int,
    action: str,
    reward: float,
    done: bool,
    error: Optional[str] = None,
) -> None:
    """Log a single step execution."""
    print(f"[STEP] step={step} action={action} reward={reward:.2f} done={done}", flush=True)
    if error:
        print(f"[ERROR] {error}", flush=True)


def log_end(
    success: bool,
    steps: int,
    score: float,
    rewards: List[float],
) -> None:
    """Log end of task evaluation."""
    total_reward = sum(rewards) if rewards else 0.0
    print(
        f"[END] success={success} steps={steps} score={score:.4f} total_reward={total_reward:.4f}",
        flush=True,
    )


# ── LLM Agent ────────────────────────────────────────────────────

SYSTEM_PROMPT = textwrap.dedent("""
You are an AI Traffic Operations Center controller managing a 4×4 city grid.

MISSION: Safely and efficiently control traffic signals, respond to incidents, 
and manage emergency dispatch to maximize throughput and safety.

CRITICAL RULES:
1. SAFETY FIRST: Never set ALL_GREEN (causes collisions). Prefer ALL_RED if uncertain.
2. HANDLE INCIDENTS: Dispatch emergency vehicles to accidents immediately.
3. DETECT VIOLATIONS: Flag traffic violations before they expire.
4. OPTIMIZE FLOW: Adjust signals to maximize throughput and minimize wait times.

AVAILABLE ACTIONS (respond with ONLY a valid JSON object, no explanation):

1. Change signal phase:
   {"action_type": "change_signal", "target_intersection": [row, col], "parameters": {"phase": "NS_GREEN|EW_GREEN|ALL_RED"}}

2. Adjust signal timing:
   {"action_type": "adjust_timing", "target_intersection": [row, col], "parameters": {"duration": 15-60}}

3. Dispatch emergency vehicle:
   {"action_type": "dispatch_emergency", "target_intersection": [row, col], "parameters": {"unit_type": "ambulance|tow_truck|fire_truck"}}

4. Reroute traffic around congestion:
   {"action_type": "reroute_traffic", "target_intersection": [row, col], "parameters": {"direction": "north|south|east|west"}}

5. Flag a pending violation:
   {"action_type": "flag_violation", "parameters": {"violation_id": "VIO-XXXX"}}

6. Clear a resolved incident:
   {"action_type": "clear_incident", "target_intersection": [row, col]}

7. Do nothing:
   {"action_type": "noop"}

RETURN FORMAT: Reply with ONLY the JSON object. No commentary, no markdown, no code fences.
""").strip()


class LLMAgent:
    """Lightweight agent using LLM for action selection."""

    def __init__(self, client: OpenAI, model: str):
        self.client = client
        self.model = model
        self.conversation_history: List[Dict[str, str]] = []
        self.rate_limit_backoff_until = 0.0

    def _build_observation_summary(self, obs_dict: Dict[str, Any]) -> str:
        """Convert observation to a concise text description for the LLM."""
        lines = []
        
        # Time and task context
        lines.append(
            f"Step {obs_dict.get('time_step', 0)}/{obs_dict.get('max_steps', '?')} | "
            f"Task: {obs_dict.get('task_name', '?')}"
        )
        
        # Active incidents (high priority)
        incidents = obs_dict.get("active_incidents", [])
        if incidents:
            severity_rank = {"critical": 3, "major": 2, "minor": 1}
            unresolved = [inc for inc in incidents if not inc.get("resolved")]
            undispatched = [inc for inc in unresolved if not inc.get("emergency_dispatched")]
            highest_severity = "none"
            if unresolved:
                highest = max(
                    unresolved,
                    key=lambda inc: severity_rank.get(str(inc.get("severity", "")).lower(), 0),
                )
                highest_severity = str(highest.get("severity", "unknown"))

            lines.append(
                f"\nState summary: active_incidents={len(incidents)} "
                f"unresolved={len(unresolved)} undispatched={len(undispatched)} "
                f"highest_severity={highest_severity}"
            )
            lines.append(f"\n⚠ ACTIVE INCIDENTS ({len(incidents)}):")
            for inc in incidents[:5]:
                loc = inc.get("location", "?")
                severity = inc.get("severity", "?")
                dispatched = "✓" if inc.get("emergency_dispatched") else "✗"
                lines.append(f"  [{dispatched}] {inc['incident_id']} ({severity}) at {loc}")
        
        # Pending violations (time-sensitive)
        violations = obs_dict.get("pending_violations", [])
        if violations:
            lines.append(f"\n⏱ VIOLATIONS ({len(violations)}):")
            for v in violations[:5]:
                expires = v.get("expires_at", "?")
                lines.append(
                    f"  {v['violation_id']}: {v['violation_type']} at {v['location']} "
                    f"(expires step {expires})"
                )
        
        # Grid state summary
        grid = obs_dict.get("grid_state", [])
        if grid:
            congested = []
            blocked = []
            for row in grid:
                for cell in row:
                    ns_q = int(cell.get("ns_queue_length", 0) or 0)
                    ew_q = int(cell.get("ew_queue_length", 0) or 0)
                    if ns_q < 0:
                        ns_q = 0
                    if ew_q < 0:
                        ew_q = 0
                    
                    if ns_q > 5 or ew_q > 5:
                        congested.append(
                            f"[{cell['row']},{cell['col']}] "
                            f"Phase:{cell['signal_phase']} NS:{ns_q} EW:{ew_q}"
                        )
                    if cell.get("is_blocked"):
                        blocked.append(f"[{cell['row']},{cell['col']}] BLOCKED")
            
            if congested:
                lines.append(f"\n🚗 CONGESTED INTERSECTIONS:")
                for c in congested[:5]:
                    lines.append(f"  {c}")
            
            if blocked:
                lines.append(f"\n🚫 BLOCKED INTERSECTIONS:")
                for b in blocked[:3]:
                    lines.append(f"  {b}")
        
        # Global metrics
        metrics = obs_dict.get("global_metrics", {})
        if metrics:
            lines.append(
                f"\n📊 Metrics: "
                f"Throughput={metrics.get('total_throughput', 0)} | "
                f"AvgWait={metrics.get('avg_wait_time', 0):.1f}s | "
                f"Waiting={metrics.get('total_waiting_vehicles', 0)} | "
                f"Congestion={metrics.get('congestion_ratio', 0):.1%}"
            )
        
        return "\n".join(lines)

    @staticmethod
    def _build_task_directive(obs_dict: Dict[str, Any]) -> str:
        task_name = str(obs_dict.get("task_name", "")).strip()
        incidents = [
            inc for inc in obs_dict.get("active_incidents", [])
            if not inc.get("resolved")
        ]

        if task_name != "multi_incident_response":
            return ""

        has_active_incidents = len(incidents) > 0
        severity_rank = {"critical": 3, "major": 2, "minor": 1}
        sorted_incidents = sorted(
            incidents,
            key=lambda inc: severity_rank.get(str(inc.get("severity", "")).lower(), 0),
            reverse=True,
        )
        ordered_ids = [str(inc.get("incident_id", "?")) for inc in sorted_incidents]

        lines = [
            "MULTI-INCIDENT TASK DIRECTIVE (STRICT):",
            "1) Identify ALL active incidents.",
            "2) Prioritize incidents by severity (critical > major > minor).",
            "3) Ensure emergency dispatch is sent to EACH unresolved incident.",
            "4) Do not ignore unresolved incidents.",
            "5) After dispatching incidents, continue traffic flow actions.",
        ]

        if has_active_incidents:
            lines.append("HARD CONSTRAINT: If any incident is unresolved, do NOT return noop.")
            lines.append("HARD CONSTRAINT: If any incident is unresolved, a non-dispatch answer is likely incorrect.")
            lines.append(f"Priority order incident_ids: {ordered_ids}")

        lines.append("Return ONLY one valid JSON action object.")
        return "\n".join(lines)

    def select_action(self, obs_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Use LLM to select next action."""
        if time.time() < self.rate_limit_backoff_until:
            return {"action_type": "noop"}

        obs_summary = self._build_observation_summary(obs_dict)
        task_directive = self._build_task_directive(obs_dict)

        user_message = (
            f"Current state:\n{obs_summary}\n\n"
            f"{task_directive}\n\n"
            "Respond with a JSON action object only."
        )
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
                timeout=30,
            )
            
            response_text = response.choices[0].message.content or ""
            action = self._parse_action_json(response_text)
            return action
            
        except Exception as e:
            error_text = str(e).lower()
            if "429" in error_text or "rate limit" in error_text:
                self.rate_limit_backoff_until = time.time() + 15.0
            print(f"[DEBUG] LLM call failed: {e}", flush=True)
            return {"action_type": "noop"}

    @staticmethod
    def _parse_action_json(response_text: str) -> Dict[str, Any]:
        """Extract JSON action from LLM response."""
        if not response_text:
            return {"action_type": "noop"}
        
        text = response_text.strip()
        
        # Remove markdown code fences
        if text.startswith("```"):
            lines = text.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            text = "\n".join(lines).strip()
        
        # Try full text
        try:
            action = json.loads(text)
            if isinstance(action, dict) and "action_type" in action:
                return action
        except json.JSONDecodeError:
            pass
        
        # Try to find JSON object in text
        match = re.search(r'\{[^{}]*"action_type"[^{}]*\}', text)
        if match:
            try:
                action = json.loads(match.group())
                if isinstance(action, dict) and "action_type" in action:
                    return action
            except json.JSONDecodeError:
                pass
        
        # Permissive JSON search
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                action = json.loads(match.group())
                if isinstance(action, dict) and "action_type" in action:
                    return action
            except json.JSONDecodeError:
                pass
        
        return {"action_type": "noop"}


def _normalize_location(location: Any) -> Optional[List[int]]:
    if isinstance(location, list) and len(location) == 2:
        try:
            return [int(location[0]), int(location[1])]
        except (TypeError, ValueError):
            return None
    return None


def _most_congested_intersection(obs_dict: Dict[str, Any]) -> Optional[List[int]]:
    grid = obs_dict.get("grid_state", [])
    best_location: Optional[List[int]] = None
    best_load = -1

    for row in grid:
        for cell in row:
            ns_queue = int(cell.get("ns_queue_length", 0) or 0)
            ew_queue = int(cell.get("ew_queue_length", 0) or 0)
            load = max(0, ns_queue) + max(0, ew_queue)
            if load > best_load:
                best_load = load
                best_location = [int(cell.get("row", 0)), int(cell.get("col", 0))]

    return best_location


def _dispatch_unit_for_severity(severity: Any) -> str:
    severity_text = str(severity).lower()
    if severity_text == "critical":
        return "fire_truck"
    if severity_text == "major":
        return "tow_truck"
    return "ambulance"


def _first_pending_violation(state: Dict[str, Any]) -> Optional[str]:
    violations = state.get("pending_violations", []) or []
    for violation in violations:
        violation_id = violation.get("violation_id")
        if violation_id:
            return str(violation_id)
    return None


def _safe_target_for_state(state: Dict[str, Any]) -> Optional[List[int]]:
    target = _most_congested_intersection(state)
    if target:
        return target
    incidents = state.get("active_incidents", []) or []
    if incidents:
        return _normalize_location(incidents[0].get("location"))
    return None


def _coerce_dict(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    return {}


def safety_filter(state: Dict[str, Any], action: Dict[str, Any]) -> Dict[str, Any]:
    """Apply a lightweight post-decision safety filter to LLM actions."""
    safe_action = dict(action or {})
    action_type = str(safe_action.get("action_type", "noop")).strip().lower()
    if action_type not in VALID_ACTION_TYPES:
        action_type = "noop"

    parameters = _coerce_dict(safe_action.get("parameters", {}))
    target_intersection = _normalize_location(safe_action.get("target_intersection"))

    if action_type == "change_signal":
        phase = str(parameters.get("phase", "ALL_RED")).upper()
        if phase == "ALL_GREEN" or phase not in {"NS_GREEN", "EW_GREEN", "ALL_RED"}:
            phase = "ALL_RED"
        parameters = {"phase": phase}
        target_intersection = target_intersection or _safe_target_for_state(state)

    elif action_type == "adjust_timing":
        try:
            duration = int(parameters.get("duration", 45))
        except (TypeError, ValueError):
            duration = 45
        duration = max(15, min(60, duration))
        parameters = {"duration": duration}
        target_intersection = target_intersection or _safe_target_for_state(state)

    elif action_type == "dispatch_emergency":
        incident_location = None
        incidents = [
            incident
            for incident in state.get("active_incidents", [])
            if not incident.get("resolved")
        ]
        if incidents:
            incident_location = _normalize_location(incidents[0].get("location"))
            parameters = {
                "unit_type": _dispatch_unit_for_severity(incidents[0].get("severity"))
            }
        else:
            parameters = {"unit_type": str(parameters.get("unit_type", "ambulance"))}
        target_intersection = incident_location or target_intersection or _safe_target_for_state(state)

    elif action_type == "reroute_traffic":
        direction = str(parameters.get("direction", "north")).lower()
        if direction not in {"north", "south", "east", "west"}:
            direction = "north"
        parameters = {"direction": direction}
        target_intersection = target_intersection or _safe_target_for_state(state)

    elif action_type == "flag_violation":
        violation_id = str(parameters.get("violation_id") or _first_pending_violation(state) or "")
        if not violation_id:
            action_type = "noop"
            parameters = {}
            target_intersection = None
        else:
            parameters = {"violation_id": violation_id}
            target_intersection = None

    elif action_type == "clear_incident":
        target_intersection = target_intersection or _safe_target_for_state(state)
        incidents = [incident for incident in state.get("active_incidents", []) if not incident.get("resolved")]
        if not incidents and not target_intersection:
            action_type = "noop"
            parameters = {}

    elif action_type == "noop":
        parameters = {}

    incidents = [
        incident
        for incident in state.get("active_incidents", [])
        if not incident.get("resolved")
    ]
    if incidents and action_type not in {"dispatch_emergency", "clear_incident"}:
        location = _normalize_location(incidents[0].get("location"))
        if location:
            return {
                "action_type": "dispatch_emergency",
                "target_intersection": location,
                "parameters": {
                    "unit_type": _dispatch_unit_for_severity(incidents[0].get("severity"))
                },
            }

    metrics = state.get("global_metrics", {}) or {}
    congestion_ratio = float(metrics.get("congestion_ratio", 0.0) or 0.0)
    if action_type == "noop" and congestion_ratio >= 0.8:
        target = _most_congested_intersection(state)
        if target:
            return {
                "action_type": "adjust_timing",
                "target_intersection": target,
                "parameters": {"duration": 45},
            }

    sanitized_action: Dict[str, Any] = {
        "action_type": action_type,
        "parameters": parameters,
    }
    if target_intersection is not None:
        sanitized_action["target_intersection"] = target_intersection

    return sanitized_action


# ── Task Evaluation ──────────────────────────────────────────────

def run_task(
    client: OpenAI,
    env: TrafficEnvironment,
    task_name: str,
    seed: int,
    verbose: bool = True,
) -> Dict[str, Any]:
    """Run one task with LLM agent and return result."""
    
    log_start(task=task_name, env_name="CityGrid", model=MODEL_NAME)
    
    agent = LLMAgent(client=client, model=MODEL_NAME)
    
    # Reset environment
    obs = env.reset(seed=seed, task_name=task_name)
    obs_dict = obs.model_dump()
    
    step = 0
    rewards: List[float] = []
    success = False
    error_msg = None
    
    task_max_steps = getattr(getattr(env, "_task", None), "max_steps", None)
    max_steps = obs_dict.get("max_steps")
    if not isinstance(max_steps, int) or max_steps <= 0:
        if isinstance(task_max_steps, int) and task_max_steps > 0:
            max_steps = task_max_steps
        else:
            max_steps = 50
    max_steps = min(max_steps, MAX_STEPS_SAFETY)
    
    try:
        while not obs_dict.get("done", False) and step < max_steps:
            step += 1
            
            # Get action from LLM
            action_dict = agent.select_action(obs_dict)
            action_dict = safety_filter(obs_dict, action_dict)
            action_type = action_dict.get("action_type", "noop")
            
            # Execute action
            action = TrafficAction(
                action_type=action_type,
                target_intersection=action_dict.get("target_intersection"),
                parameters=action_dict.get("parameters", {}),
            )
            
            obs = env.step(action)
            obs_dict = obs.model_dump()
            
            reward = float(obs_dict.get("reward", 0.0) or 0.0)
            done = bool(obs_dict.get("done", False))
            
            rewards.append(reward)
            
            log_step(
                step=step,
                action=action_type,
                reward=reward,
                done=done,
                error=None,
            )
            
            if verbose:
                print(
                    f"  [{step}/{max_steps}] {action_type} → reward={reward:+.3f}",
                    flush=True,
                )
        
        # Get final score from environment's grader
        final_score = float(env._state.score or 0.0)
        final_score = clamp_open_unit_interval(final_score)
        success = final_score > SCORE_EPS
        
    except Exception as e:
        error_msg = str(e)
        final_score = SCORE_EPS
        if verbose:
            print(f"  [ERROR] {error_msg}", flush=True)
    
    log_end(
        success=success,
        steps=step,
        score=final_score,
        rewards=rewards,
    )
    
    return {
        "task": task_name,
        "seed": seed,
        "steps": step,
        "score": round(final_score, 4),
        "total_reward": round(sum(rewards), 4),
        "success": success,
        "error": error_msg,
    }


# ── Multi-Seed Evaluation ────────────────────────────────────────

def run_multi_seed_evaluation(
    client: OpenAI,
    seeds: List[int],
    output_file: str = "inference_results.json",
    leaderboard_file: str = "leaderboard.csv",
) -> None:
    """Run all tasks across multiple seeds and collect robustness statistics."""
    
    print("\n" + "=" * 70)
    print("MULTI-SEED ROBUSTNESS EVALUATION")
    print("=" * 70)
    print(f"Model: {MODEL_NAME}")
    print(f"Seeds: {seeds}")
    print(f"Tasks: {TASKS}\n")
    
    env = TrafficEnvironment()
    per_task_scores: Dict[str, List[float]] = {t: [] for t in TASKS}
    all_records: List[Dict[str, Any]] = []
    
    start_time = time.time()
    total_runs = len(seeds) * len(TASKS)
    run_count = 0
    
    for seed in seeds:
        for task_name in TASKS:
            run_count += 1
            print(f"\n[{run_count}/{total_runs}] Task: {task_name} | Seed: {seed}")
            print("-" * 70)
            
            result = run_task(
                client=client,
                env=env,
                task_name=task_name,
                seed=seed,
                verbose=False,
            )
            
            per_task_scores[task_name].append(result["score"])
            all_records.append(result)
            
            print(
                f"Result: score={result['score']:.4f} | "
                f"reward={result['total_reward']:.4f} | steps={result['steps']}",
                flush=True,
            )
    
    elapsed = time.time() - start_time
    
    # Compute statistics
    print("\n" + "=" * 70)
    print("ROBUSTNESS STATISTICS")
    print("=" * 70)
    
    per_task_stats: Dict[str, Dict[str, float]] = {}
    all_scores: List[float] = []
    
    for task_name in TASKS:
        scores = per_task_scores[task_name]
        all_scores.extend(scores)
        
        mean_score = statistics.mean(scores) if scores else 0.0
        std_score = (
            statistics.pstdev(scores) if len(scores) > 1 else 0.0
        )
        min_score = min(scores) if scores else 0.0
        max_score = max(scores) if scores else 0.0
        
        per_task_stats[task_name] = {
            "mean": round(mean_score, 4),
            "std": round(std_score, 4),
            "min": round(min_score, 4),
            "max": round(max_score, 4),
        }
        
        print(
            f"{task_name:<30} | mean={mean_score:.4f} std={std_score:.4f} "
            f"min={min_score:.4f} max={max_score:.4f}"
        )
    
    overall_mean = statistics.mean(all_scores) if all_scores else 0.0
    overall_std = (
        statistics.pstdev(all_scores) if len(all_scores) > 1 else 0.0
    )
    overall_min = min(all_scores) if all_scores else 0.0
    overall_max = max(all_scores) if all_scores else 0.0
    
    print("-" * 70)
    print(f"{'OVERALL':<30} | mean={overall_mean:.4f} std={overall_std:.4f} "
          f"min={overall_min:.4f} max={overall_max:.4f}")
    print(f"\nTotal evaluation time: {elapsed:.2f}s ({elapsed/60:.1f}m)")
    
    # Save results
    results_output = {
        "configuration": {
            "api_base_url": API_BASE_URL,
            "model": MODEL_NAME,
            "temperature": TEMPERATURE,
            "max_tokens": MAX_TOKENS,
        },
        "evaluation": {
            "seeds": seeds,
            "tasks": TASKS,
            "total_runs": total_runs,
            "elapsed_seconds": round(elapsed, 2),
        },
        "statistics": {
            "overall": {
                "mean": round(overall_mean, 4),
                "std": round(overall_std, 4),
                "min": round(overall_min, 4),
                "max": round(overall_max, 4),
            },
            "per_task": per_task_stats,
        },
        "runs": all_records,
    }
    
    with open(output_file, "w") as f:
        json.dump(results_output, f, indent=2)
    print(f"\n✓ Results saved to {output_file}")
    
    # Save CSV leaderboard
    with open(leaderboard_file, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["task", "seed", "score", "total_reward", "steps"])
        for record in all_records:
            writer.writerow([
                record["task"],
                record["seed"],
                record["score"],
                record["total_reward"],
                record["steps"],
            ])
    print(f"✓ Leaderboard saved to {leaderboard_file}")


# ── Main ──────────────────────────────────────────────────────────

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="CityGrid Traffic Incident Response — Baseline Inference"
    )
    parser.add_argument(
        "--multi-seed",
        action="store_true",
        help="Run robustness evaluation across multiple seeds",
    )
    parser.add_argument(
        "--seeds",
        default="42,7,21,100,123",
        help="Comma-separated seed list",
    )
    parser.add_argument(
        "--output-file",
        default="inference_results.json",
        help="Output JSON results file",
    )
    parser.add_argument(
        "--leaderboard-file",
        default="leaderboard.csv",
        help="Output CSV leaderboard file",
    )
    
    args = parser.parse_args()
    
    print("=" * 70)
    print("CityGrid Traffic Incident Response — Baseline Inference")
    print("=" * 70)
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Model: {MODEL_NAME}")
    print(f"Temperature: {TEMPERATURE}")
    print(f"Max Tokens: {MAX_TOKENS}\n")
    
    # Validate configuration
    if not API_KEY:
        print(
            "⚠ WARNING: No API key found.\n"
            "  Please set HF_TOKEN or OPENAI_API_KEY environment variable.\n"
            "  LLM calls will fail without a valid API key.\n"
        )
        sys.exit(1)
    
    # Create API client
    try:
        client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY, max_retries=0)
    except Exception as e:
        print(f"✗ Failed to initialize OpenAI client: {e}")
        sys.exit(1)
    
    # Run evaluation
    if args.multi_seed:
        try:
            seeds = [int(s.strip()) for s in args.seeds.split(",")]
        except ValueError:
            print(f"✗ Invalid seed list: {args.seeds}")
            sys.exit(1)
        
        run_multi_seed_evaluation(
            client=client,
            seeds=seeds,
            output_file=args.output_file,
            leaderboard_file=args.leaderboard_file,
        )
    else:
        # Single run on all tasks with default seeds
        env = TrafficEnvironment()
        results = []
        
        print("\nRunning all tasks with default seeds...\n")
        for i, task_name in enumerate(TASKS, 1):
            print(f"\n[{i}/{len(TASKS)}] {task_name}")
            print("-" * 70)
            
            seed = [42, 123, 456][i - 1]  # Use different seed per task
            result = run_task(
                client=client,
                env=env,
                task_name=task_name,
                seed=seed,
                verbose=False,
            )
            results.append(result)
        
        # Summary
        print("\n" + "=" * 70)
        print("EVALUATION SUMMARY")
        print("=" * 70)
        print(f"{'Task':<30} {'Score':>10} {'Reward':>10} {'Steps':>6} {'Status':>8}")
        print("-" * 70)
        
        scores = []
        for r in results:
            status = "✓ PASS" if r["success"] else "✗ FAIL"
            print(
                f"{r['task']:<30} {r['score']:>10.4f} {r['total_reward']:>10.4f} "
                f"{r['steps']:>6} {status:>8}"
            )
            scores.append(r["score"])
        
        if scores:
            avg_score = sum(scores) / len(scores)
            print("-" * 70)
            print(f"{'Average Score':<30} {avg_score:>10.4f}")
        
        print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
