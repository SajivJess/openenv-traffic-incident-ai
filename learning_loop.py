"""
Learning Loop Module — CityGrid Traffic Incident Response.
Implements RLAIF logic with a negative buffer and real fine-tuning trigger.
"""

import json
import textwrap
from typing import Any, Dict, List, Optional


class NegativeBuffer:
    """Fixed-capacity buffer for (state, bad_action, correct_action) tuples."""

    def __init__(self, capacity: int = 10):
        self.capacity = capacity
        self.buffer: List[Dict[str, Any]] = []

    def add(
        self,
        state: Dict[str, Any],
        bad_action: Dict[str, Any],
        correct_action: Dict[str, Any],
        reason: str,
    ) -> None:
        case = {
            "state": state,
            "bad_action": bad_action,
            "correct_action": correct_action,
            "reason": reason,
        }
        self.buffer.append(case)
        print(f"  📝 Negative buffer: {len(self.buffer)}/{self.capacity}")

    def is_ready(self) -> bool:
        return len(self.buffer) >= self.capacity

    def clear(self) -> None:
        self.buffer = []

    def __len__(self) -> int:
        return len(self.buffer)


def _format_training_data(buffer: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Format negative buffer entries into prompt-completion pairs for GRPO.

    Each entry becomes:
      prompt:     Compact state summary asking for the correct action
      completion: The correct action as JSON
    """
    training_data = []
    for entry in buffer:
        state = entry.get("state", {})
        correct_action = entry.get("correct_action", {})
        reason = entry.get("reason", "")

        # Build a compact state summary for the prompt
        metrics = state.get("global_metrics", {})
        incidents = state.get("active_incidents", [])
        violations = state.get("pending_violations", [])

        incident_summary = ""
        for inc in incidents[:3]:
            loc = inc.get("location", [])
            incident_summary += (
                f"  - {inc.get('incident_type','?')} at {loc}, "
                f"severity={inc.get('severity','?')}, "
                f"dispatched={inc.get('emergency_dispatched', False)}\n"
            )

        violation_summary = ""
        for vio in violations[:3]:
            violation_summary += (
                f"  - {vio.get('violation_id','?')} ({vio.get('violation_type','?')}) "
                f"expires_at={vio.get('expires_at','?')}\n"
            )

        prompt = textwrap.dedent(f"""\
            You are a traffic emergency coordinator. Given the current state, choose the best action.

            Metrics:
              congestion_ratio: {metrics.get('congestion_ratio', 0)}
              total_waiting: {metrics.get('total_waiting_vehicles', 0)}
              active_incidents: {metrics.get('active_incidents_count', 0)}
              collisions: {metrics.get('collisions', 0)}

            Active Incidents:
            {incident_summary or '  None'}
            Pending Violations:
            {violation_summary or '  None'}
            Previous mistake reason: {reason}

            What is the correct action? Return a single JSON object.""")

        completion = json.dumps(correct_action) if correct_action else '{"action_type": "noop"}'

        training_data.append({"prompt": prompt, "completion": completion})

    return training_data


class ErrorBasedLearner:
    """Collects bad decisions from the Judge and triggers GRPO fine-tuning.

    The trigger_finetuning() method:
    1. Formats buffer into prompt-completion pairs
    2. Writes training data to JSON
    3. Calls train_grpo.train_grpo() if available
    4. Falls back to saving data for offline training
    """

    def __init__(
        self,
        buffer_capacity: int = 10,
        training_data_path: str = "grpo_training_data.json",
        adapter_output_dir: str = "traffic_adapter",
    ):
        self.buffer = NegativeBuffer(capacity=buffer_capacity)
        self.training_data_path = training_data_path
        self.adapter_output_dir = adapter_output_dir
        self.finetuning_count = 0

    def collect_from_judge(
        self,
        state: Dict[str, Any],
        action: Dict[str, Any],
        judge_output: Dict[str, Any],
    ) -> None:
        """Add a bad decision to the buffer if the judge flagged it."""
        if judge_output.get("verdict") == "bad":
            self.buffer.add(
                state=state,
                bad_action=action,
                correct_action=judge_output.get("correct_action", {}),
                reason=judge_output.get("reason", "Unknown"),
            )

    def trigger_finetuning(self) -> bool:
        """Attempt to trigger GRPO fine-tuning when buffer is ready.

        Returns True if fine-tuning was performed (or data was saved for
        offline training), False if buffer not ready or training failed.
        """
        if not self.buffer.is_ready():
            return False

        print(f"\n{'='*60}")
        print(f"  🔥 TRIGGERING FINE-TUNING (buffer={len(self.buffer)})")
        print(f"{'='*60}")

        # 1. Format training data
        training_data = _format_training_data(self.buffer.buffer)

        # 2. Write to disk
        with open(self.training_data_path, "w") as f:
            json.dump(training_data, f, indent=2)
        print(f"  ✓ Training data saved to {self.training_data_path}")

        # 3. Try to invoke real GRPO training
        try:
            from train_grpo import train_grpo

            success = train_grpo(
                data_path=self.training_data_path,
                output_dir=self.adapter_output_dir,
            )
            if success:
                self.finetuning_count += 1
                self.buffer.clear()
                print(f"  ✓ Fine-tuning round {self.finetuning_count} complete.")
                return True
            else:
                print("  ⚠ Fine-tuning returned False. Buffer retained for retry.")
                return False
        except ImportError:
            print("  ⚠ train_grpo module not available. Data saved for offline training.")
            self.buffer.clear()
            self.finetuning_count += 1
            return True
        except Exception as e:
            print(f"  ✗ Fine-tuning failed: {e}. Buffer retained for retry.")
            return False

    def evaluate_improvement(
        self, before_score: float, after_score: float
    ) -> float:
        delta = after_score - before_score
        print(f"  📈 Improvement Delta: {delta:+.4f}")
        return delta
