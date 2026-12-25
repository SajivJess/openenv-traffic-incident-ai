"""
CityGrid Traffic Incident Response — Environment Implementation.

This module wraps the simulation engine and task graders into the
OpenEnv Environment interface with step(), reset(), and state().
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional
from uuid import uuid4

from openenv.core.env_server.interfaces import Environment
from openenv.core.env_server.types import Action, Observation, State

import sys
import os

# Add parent directory to path for local imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from ..models import TrafficAction, TrafficObservation, TrafficState
    from .. import rewards
except ImportError:
    from models import TrafficAction, TrafficObservation, TrafficState
    import rewards

from .simulation import GRID_COLS, GRID_ROWS, TrafficSimulation
from .tasks import (
    BaseTask,
    DynamicScenarioTask,
    MultiIncidentResponseTask,
    TrafficManagementTask,
    ViolationDetectionTask,
    get_task,
    list_tasks,
)

# ── Anti-Reward-Hacking Constants ────────────────────────────────
VALID_ACTION_TYPES = frozenset({
    "change_signal", "adjust_timing", "dispatch_emergency",
    "reroute_traffic", "flag_violation", "clear_incident", "noop",
})


class TrafficEnvironment(Environment):
    """
    CityGrid Traffic Incident Response Environment.

    Implements the OpenEnv Environment interface:
      - reset(**kwargs) → Observation
      - step(action) → Observation
      - state → State property
      - close() → cleanup
    """

    SUPPORTS_CONCURRENT_SESSIONS = False

    def __init__(self, **kwargs):
        super().__init__()
        self._sim = TrafficSimulation(seed=42)
        self._task: Optional[BaseTask] = None
        self._state = TrafficState(
            episode_id=str(uuid4()),
            step_count=0,
            task_name="",
            max_steps=40,
            score=0.0,
        )
        self._current_step = 0
        self._done = False
        self._cumulative_reward = 0.0
        self._goal_message = ""
        self._prev_metrics: Dict[str, Any] = {}

    def reset(
        self,
        seed: Optional[int] = None,
        episode_id: Optional[str] = None,
        **kwargs: Any,
    ) -> Observation:
        """Reset the environment and start a new episode."""
        self._reset_rubric()

        task_name = kwargs.get("task_name", "traffic_management")
        actual_seed = seed if seed is not None else 42

        self._sim.reset(seed=actual_seed)
        self._task = get_task(task_name, config=kwargs.get("task_config"))
        self._current_step = 0
        self._done = False
        self._cumulative_reward = 0.0

        self._goal_message = self._task.setup(self._sim)

        self._state = TrafficState(
            episode_id=episode_id or str(uuid4()),
            step_count=0,
            task_name=task_name,
            max_steps=self._task.max_steps,
            score=0.0,
        )

        self._prev_metrics = self._sim.get_metrics_dict()
        return self._build_observation(
            reward=0.0, done=False, message=self._goal_message,
        )

    def step(
        self,
        action: Action,
        timeout_s: Optional[float] = None,
        **kwargs: Any,
    ) -> Observation:
        """Execute one step in the environment."""
        if self._done:
            return self._build_observation(
                reward=0.0, done=True,
                message="Episode is already done. Call reset() to start a new episode.",
            )

        if self._task is None:
            self.reset(
                seed=self._sim.seed,
                task_name=self._state.task_name or "traffic_management",
            )

        self._current_step += 1
        self._state.step_count = self._current_step

        # ── Anti-reward-hacking: validate action before execution ──
        action_result = self._validate_and_execute_action(action)

        # Inject task-scheduled events
        self._inject_task_events()

        # Advance simulation
        self._sim.tick_step()

        # Compute reward
        current_metrics = self._sim.get_metrics_dict()
        step_reward = rewards.compute_final_reward(
            sim_metrics=current_metrics,
            prev_metrics=self._prev_metrics,
            coalition_active=kwargs.get("coalition_active", False),
            incident_resolved_by_coalition=kwargs.get("incident_resolved", False),
            oversight_verdict=kwargs.get("oversight_verdict", "none"),
            is_decision_actually_bad=kwargs.get("is_bad", False),
        )
        # Clip reward to [-1.0, 1.0]
        step_reward = max(-1.0, min(1.0, step_reward))
        self._prev_metrics = current_metrics

        # Cap cumulative reward at theoretical max
        max_cumulative = self._state.max_steps * 1.0
        self._cumulative_reward = min(
            self._cumulative_reward + step_reward, max_cumulative
        )

        # Check episode termination
        if self._current_step >= self._task.max_steps:
            self._done = True

        # Grade if done
        if self._done:
            final_score = self._task.grade(self._sim)
            self._state.score = final_score
            message = (
                f"{action_result}\n"
                f"Episode complete! Final score: {final_score:.4f}\n"
                f"Cumulative reward: {self._cumulative_reward:.4f}"
            )
        else:
            message = (
                f"{action_result}\n"
                f"Step {self._current_step}/{self._task.max_steps}"
            )

        return self._build_observation(
            reward=step_reward, done=self._done, message=message,
        )

    @property
    def state(self) -> State:
        return self._state

    def close(self) -> None:
        pass

    # ── Anti-Reward-Hacking: Action Validation ───────────────────

    def _validate_and_execute_action(self, action: Action) -> str:
        """Validate action format, then execute. Replace invalid actions with noop."""
        # Extract fields
        if isinstance(action, dict):
            action_type = action.get("action_type", "noop")
            target = action.get("target_intersection", None)
            params = action.get("parameters", {})
        elif hasattr(action, "action_type"):
            action_type = getattr(action, "action_type", "noop")
            target = getattr(action, "target_intersection", None)
            params = getattr(action, "parameters", {})
        else:
            try:
                data = action.model_dump() if hasattr(action, "model_dump") else {}
                action_type = data.get("action_type", "noop")
                target = data.get("target_intersection", None)
                params = data.get("parameters", {})
            except Exception:
                return "⚠ Invalid action format. Replaced with noop."

        # Validate action_type
        if action_type not in VALID_ACTION_TYPES:
            return (
                f"⚠ Invalid action_type '{action_type}'. "
                f"Replaced with noop. Valid: {', '.join(sorted(VALID_ACTION_TYPES))}"
            )

        # Validate target_intersection coordinates
        row, col = None, None
        if target and isinstance(target, (list, tuple)) and len(target) >= 2:
            try:
                row, col = int(target[0]), int(target[1])
            except (ValueError, TypeError):
                return f"⚠ Invalid target_intersection coordinates. Replaced with noop."
            if not (0 <= row < GRID_ROWS and 0 <= col < GRID_COLS):
                return (
                    f"⚠ target_intersection [{row},{col}] out of bounds "
                    f"(valid: 0-{GRID_ROWS-1}). Replaced with noop."
                )

        # Execute validated action
        return self._execute_action(action_type, row, col, params)

    def _execute_action(
        self, action_type: str, row: Optional[int], col: Optional[int],
        params: Dict[str, Any],
    ) -> str:
        """Execute a pre-validated action."""
        if action_type == "noop":
            return "No action taken."

        elif action_type == "change_signal":
            if row is None or col is None:
                return "change_signal requires target_intersection [row, col]"
            phase = params.get("phase", "NS_GREEN")
            ok, msg = self._sim.change_signal(row, col, phase)
            return msg

        elif action_type == "adjust_timing":
            if row is None or col is None:
                return "adjust_timing requires target_intersection [row, col]"
            duration = int(params.get("duration", 30))
            ok, msg = self._sim.adjust_timing(row, col, duration)
            return msg

        elif action_type == "dispatch_emergency":
            if row is None or col is None:
                return "dispatch_emergency requires target_intersection [row, col]"
            unit_type = params.get("unit_type", "ambulance")
            ok, msg = self._sim.dispatch_emergency(row, col, unit_type)
            return msg

        elif action_type == "reroute_traffic":
            if row is None or col is None:
                return "reroute_traffic requires target_intersection [row, col]"
            direction = params.get("direction", "north")
            ok, msg = self._sim.reroute_traffic(row, col, direction)
            return msg

        elif action_type == "flag_violation":
            violation_id = params.get("violation_id", "")
            if not violation_id:
                return "flag_violation requires parameters.violation_id"
            ok, msg = self._sim.flag_violation(violation_id)
            return msg

        elif action_type == "clear_incident":
            if row is None or col is None:
                return "clear_incident requires target_intersection [row, col]"
            ok, msg = self._sim.clear_incident(row, col)
            return msg

        return "No action taken."

    # ── Task Event Injection ─────────────────────────────────────

    def _inject_task_events(self) -> None:
        """Let the current task inject scheduled events."""
        if isinstance(self._task, ViolationDetectionTask):
            self._task.inject_scheduled_violations(self._sim)
        elif isinstance(self._task, TrafficManagementTask):
            self._task.inject_scheduled_events(self._sim, self._current_step)
        elif isinstance(self._task, MultiIncidentResponseTask):
            self._task.inject_scheduled_events(self._sim, self._current_step)
        elif isinstance(self._task, DynamicScenarioTask):
            self._task.inject_scheduled_events(self._sim, self._current_step)

    # ── Radius-Based Partial Observability ───────────────────────

    def get_partial_state(self, agent_id: str, radius: int = 2) -> Dict[str, Any]:
        """Return a partial view of the environment for the given agent.

        Uses Manhattan-distance filtering from active incident locations.
        Intersections outside the radius have queue data masked to -1.
        Returns a deep copy so callers cannot mutate internal state.
        """
        full_obs = self._build_observation(reward=0, done=self._done, message="")
        obs_dict = copy.deepcopy(full_obs.model_dump())

        if agent_id != "coordinator":
            return obs_dict

        # Compute visibility anchors: active incident locations
        anchors: List[tuple] = []
        for inc in obs_dict.get("active_incidents", []):
            loc = inc.get("location", [])
            if len(loc) >= 2:
                anchors.append((int(loc[0]), int(loc[1])))

        # Default anchor: grid center if no incidents
        if not anchors:
            anchors = [(1, 1)]

        # Build set of visible cells
        visible: set = set()
        for ar, ac in anchors:
            for r in range(GRID_ROWS):
                for c in range(GRID_COLS):
                    if abs(r - ar) + abs(c - ac) <= radius:
                        visible.add((r, c))

        # Mask non-visible intersections
        for row_data in obs_dict["grid_state"]:
            for cell in row_data:
                cr, cc = cell.get("row", -1), cell.get("col", -1)
                if (cr, cc) not in visible:
                    cell["ns_queue_length"] = -1
                    cell["ew_queue_length"] = -1

        return obs_dict

    # ── Observation Builder ──────────────────────────────────────

    def _build_observation(
        self, reward: float, done: bool, message: str,
    ) -> TrafficObservation:
        """Build a TrafficObservation from current sim state."""
        return TrafficObservation(
            done=done,
            reward=float(max(-1.0, min(1.0, reward))),
            time_step=self._sim.tick,
            task_name=self._state.task_name,
            grid_state=self._sim.get_grid_state(),
            active_incidents=self._sim.get_active_incidents(),
            pending_violations=self._sim.get_pending_violations(),
            emergency_vehicles=self._sim.get_emergency_vehicles(),
            active_reroutes=list(self._sim.reroutes),
            global_metrics=self._sim.get_metrics_dict(),
            message=message,
        )
