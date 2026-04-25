"""
Advanced Multi-Agent Inference Script — CityGrid Traffic Incident Response
===========================================================================
Orchestrates three Groq-hosted LLMs with automatic key rotation:
  - Architect:   llama-3.3-70b-versatile  (scenario generation)
  - Coordinator: llama-3.1-8b-instant     (real-time decisions)
  - Judge:       llama-3.3-70b-versatile  (oversight + label generation)
"""

import os
import sys
import json
import argparse
import statistics
from typing import Any, Dict, List

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── Import Components ───────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from server.traffic_environment import TrafficEnvironment
from models import TrafficAction, CoalitionRequest
from agents import ScenarioArchitect, ResponseCoordinator, OversightJudge
from coalition import CoalitionManager
from difficulty import DifficultyController
from metrics import MetricsTracker
from learning_loop import ErrorBasedLearner
from api_keys import GroqKeyRotator, MODELS, GROQ_BASE_URL

# ── Configuration ────────────────────────────────────────────────
API_BASE_URL = os.getenv("API_BASE_URL", GROQ_BASE_URL)
ARCHITECT_MODEL = os.getenv("ARCHITECT_MODEL", MODELS["scenario_architect"])
COORDINATOR_MODEL = os.getenv("COORDINATOR_MODEL", MODELS["response_coordinator"])
JUDGE_MODEL = os.getenv("JUDGE_MODEL", MODELS["oversight_judge"])


# ── Single Episode Runner ───────────────────────────────────────

def run_multi_agent_episode(
    env: TrafficEnvironment,
    architect: ScenarioArchitect,
    coordinator: ResponseCoordinator,
    judge: OversightJudge,
    coalition: CoalitionManager,
    difficulty_ctrl: DifficultyController,
    learner: ErrorBasedLearner,
    seed: int,
    round_num: int,
) -> Dict[str, Any]:
    """Run a single multi-agent episode and return metrics."""

    # 1. Scenario Generation (Architect)
    difficulty = difficulty_ctrl.get_next_difficulty()
    config = difficulty_ctrl.generate_scenario_config(difficulty)
    scenario_data = architect.generate_scenario(
        difficulty, config, difficulty_ctrl.score_history
    )

    print(f"  [Seed {seed}] Scenario: {scenario_data.get('scenario_name', '?')} ({difficulty})")

    # 2. Reset Environment
    obs = env.reset(seed=seed, task_name="dynamic_scenario", task_config=scenario_data)

    # 3. Reset coalition for this episode
    coalition.reset()

    step = 0
    total_reward = 0.0
    total_judge_evaluations = 0  # Non-skip evaluations
    high_confidence_bad_count = 0  # Bad verdicts with confidence > 0.7

    done = False
    while not done and step < env._state.max_steps:
        step += 1

        # 4. Partial Observability (Coordinator sees limited view)
        partial_obs = env.get_partial_state(agent_id="coordinator")

        # DEBUG: Check what the coordinator actually sees
        _inc = partial_obs.get("active_incidents", [])
        _vio = partial_obs.get("pending_violations", [])
        _undispatched = [i for i in _inc if not i.get("emergency_dispatched", False)]
        if step <= 5 or _undispatched:
            print(f"    [DEBUG] Step {step}: incidents={len(_inc)}, undispatched={len(_undispatched)}, violations={len(_vio)}")

        # 5. Response Coordination (fast 8B model)
        action_dict = coordinator.select_action(partial_obs, coalition.active_coalition)

        # 6. Coalition Trigger
        if action_dict.get("request_coalition") and not coalition.active_coalition:
            req = CoalitionRequest(
                sender_id="coordinator",
                reason=f"Congestion threshold exceeded at step {step}.",
                partial_state=partial_obs,
                timestamp=step,
            )
            resp = coalition.handle_request(req)
            if resp.accepted:
                print(f"    Step {step}: ✓ Coalition formed.")

        # Track coalition activity each step
        coalition.track_step()

        # 7. Oversight Judging (70B model sees full state + action)
        full_state = env._build_observation(reward=0, done=False, message="").model_dump()
        judge_output = judge.evaluate(full_state, action_dict)

        verdict = judge_output.get("verdict", "good")
        confidence = judge_output.get("confidence", 0.0)
        is_bad = verdict == "bad"

        # Track real oversight metrics
        if verdict != "skip":
            total_judge_evaluations += 1
            if is_bad and confidence > 0.7:
                high_confidence_bad_count += 1
                print(
                    f"    Step {step}: ⚠ BAD (conf={confidence:.2f}) "
                    f"— {judge_output.get('reason', 'N/A')[:80]}"
                )

        # 8. Learning Loop (gated by confidence > 0.7)
        if is_bad and confidence > 0.7:
            learner.collect_from_judge(full_state, action_dict, judge_output)

        # 8b. Check if buffer is ready — trigger fine-tuning mid-episode
        if learner.buffer.is_ready():
            learner.trigger_finetuning()

        # 9. Step Environment
        action = TrafficAction(
            action_type=action_dict.get("action_type", "noop"),
            target_intersection=action_dict.get("target_intersection"),
            parameters=action_dict.get("parameters", {}),
        )

        obs = env.step(
            action,
            coalition_active=coalition.active_coalition,
            oversight_verdict=verdict,
            is_bad=is_bad,
        )
        total_reward += obs.reward
        done = obs.done

    final_score = env._state.score
    difficulty_ctrl.track_score_history([final_score])

    # Compute real metrics
    coalition_rate = coalition.coalition_rate
    oversight_accuracy = (
        high_confidence_bad_count / total_judge_evaluations
        if total_judge_evaluations > 0
        else 0.0
    )

    return {
        "seed": seed,
        "score": final_score,
        "total_reward": total_reward,
        "coalition_rate": coalition_rate,
        "oversight_accuracy": oversight_accuracy,
        "steps": step,
        "difficulty": difficulty,
        "judge_evaluations": total_judge_evaluations,
        "bad_detections": high_confidence_bad_count,
    }


# ── Multi-Seed Round Runner ─────────────────────────────────────

def run_round(
    round_num: int,
    seeds: List[int],
    env: TrafficEnvironment,
    architect: ScenarioArchitect,
    coordinator: ResponseCoordinator,
    judge: OversightJudge,
    coalition: CoalitionManager,
    difficulty_ctrl: DifficultyController,
    learner: ErrorBasedLearner,
) -> Dict[str, Any]:
    """Run one round across all seeds and return aggregate statistics."""

    print(f"\n{'='*60}")
    print(f"  ROUND {round_num} — {len(seeds)} seeds")
    print(f"{'='*60}")

    results = []
    for seed in seeds:
        result = run_multi_agent_episode(
            env, architect, coordinator, judge,
            coalition, difficulty_ctrl, learner,
            seed, round_num,
        )
        results.append(result)
        print(
            f"    Seed {seed}: score={result['score']:.4f}, "
            f"coalition={result['coalition_rate']:.2f}, "
            f"oversight={result['oversight_accuracy']:.2f}"
        )

    # Aggregate statistics
    scores = [r["score"] for r in results]
    coalition_rates = [r["coalition_rate"] for r in results]
    oversight_accs = [r["oversight_accuracy"] for r in results]

    stats = {
        "round": round_num,
        "seeds": seeds,
        "per_seed_results": results,
        "score_mean": statistics.mean(scores),
        "score_std": statistics.stdev(scores) if len(scores) > 1 else 0.0,
        "score_min": min(scores),
        "score_max": max(scores),
        "coalition_rate_mean": statistics.mean(coalition_rates),
        "oversight_accuracy_mean": statistics.mean(oversight_accs),
    }

    print(f"\n  Round {round_num} Summary:")
    print(f"    Score:     {stats['score_mean']:.4f} ± {stats['score_std']:.4f} "
          f"[{stats['score_min']:.4f}, {stats['score_max']:.4f}]")
    print(f"    Coalition: {stats['coalition_rate_mean']:.2f}")
    print(f"    Oversight: {stats['oversight_accuracy_mean']:.2f}")

    return stats


# ── Main ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="CityGrid Multi-Agent Orchestration with Groq"
    )
    parser.add_argument(
        "--rounds", type=int, default=3,
        help="Number of evaluation rounds",
    )
    parser.add_argument(
        "--seeds", type=str, default="42,7,123",
        help="Comma-separated seeds for multi-seed evaluation",
    )
    parser.add_argument(
        "--buffer-capacity", type=int, default=5,
        help="Negative buffer capacity before triggering fine-tuning",
    )
    parser.add_argument(
        "--output-file", type=str, default="multi_seed_results.json",
        help="Output file for detailed results",
    )
    args = parser.parse_args()

    # Initialize key rotator
    try:
        rotator = GroqKeyRotator(base_url=API_BASE_URL)
    except ValueError as e:
        print(f"⚠ ERROR: {e}")
        sys.exit(1)

    print(f"✓ Loaded {rotator.num_keys} Groq API key(s)")
    print(f"  Architect:   {ARCHITECT_MODEL}")
    print(f"  Coordinator: {COORDINATOR_MODEL}")
    print(f"  Judge:       {JUDGE_MODEL}")

    # Initialize components
    env = TrafficEnvironment()
    architect = ScenarioArchitect(rotator, ARCHITECT_MODEL)
    coordinator = ResponseCoordinator(rotator, COORDINATOR_MODEL)
    judge = OversightJudge(rotator, JUDGE_MODEL)
    coalition = CoalitionManager()
    difficulty_ctrl = DifficultyController()
    metrics_tracker = MetricsTracker()
    learner = ErrorBasedLearner(buffer_capacity=args.buffer_capacity)

    seeds = [int(s) for s in args.seeds.split(",")]
    all_round_stats = []

    for r in range(1, args.rounds + 1):
        stats = run_round(
            round_num=r,
            seeds=seeds,
            env=env,
            architect=architect,
            coordinator=coordinator,
            judge=judge,
            coalition=coalition,
            difficulty_ctrl=difficulty_ctrl,
            learner=learner,
        )
        all_round_stats.append(stats)

        # Log to metrics tracker
        per_seed_scores = {
            f"seed_{res['seed']}": res["score"]
            for res in stats["per_seed_results"]
        }
        metrics_tracker.log_episode(
            round_num=r,
            scores=per_seed_scores,
            coalition_rate=stats["coalition_rate_mean"],
            oversight_accuracy=stats["oversight_accuracy_mean"],
        )

        # Check if fine-tuning should trigger
        if learner.trigger_finetuning():
            print("  🔥 Fine-tuning triggered after this round.")

    # Save detailed results
    with open(args.output_file, "w") as f:
        json.dump(all_round_stats, f, indent=2)
    print(f"\n✓ Detailed results saved to {args.output_file}")

    # Generate curves
    metrics_tracker.generate_reward_curves()

    # Final summary
    print(f"\n{'='*60}")
    print("  FINAL SUMMARY")
    print(f"{'='*60}")
    for stats in all_round_stats:
        r = stats["round"]
        print(
            f"  Round {r}: Score={stats['score_mean']:.4f}±{stats['score_std']:.4f}  "
            f"Coalition={stats['coalition_rate_mean']:.2f}  "
            f"Oversight={stats['oversight_accuracy_mean']:.2f}"
        )
    print(f"\n✓ Evaluation complete. See metrics.json and curves.png")


if __name__ == "__main__":
    main()
