"""
CityGrid Traffic Incident Response — Environment Implementation.

This module wraps the simulation engine and task graders into the
OpenEnv Environment interface with step(), reset(), and state().
"""

from __future__ import annotations

from typing import Any, Optional
from uuid import uuid4

from openenv.core.env_server.interfaces import Environment
from openenv.core.env_server.types import Action, Observation, State

import sys
import os

# Add parent directory to path for local imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from ..models import TrafficAction, TrafficObservation, TrafficState
except ImportError:
    from models import TrafficAction, TrafficObservation, TrafficState

from .simulation import TrafficSimulation
from .tasks import (
    BaseTask,
    MultiIncidentResponseTask,
    TrafficManagementTask,
    ViolationDetectionTask,
    get_task,
    list_tasks,
)


class TrafficEnvironment(Environment):
    """
    CityGrid Traffic Incident Response Environment.

    Implements the OpenEnv Environment interface:
      - reset(**kwargs) → Observation
      - step(action) → Observation
      - state → State property
      - close() → cleanup
    """

    # Single-session mode keeps API calls validator-friendly (reset -> step)
    # without requiring explicit session identifiers from clients.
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

    def reset(
        self,
        seed: Optional[int] = None,
        episode_id: Optional[str] = None,
        **kwargs: Any,
    ) -> Observation:
        """Reset the environment and start a new episode.

        Args:
            seed: Random seed for reproducibility (default: 42)
            episode_id: Custom episode ID
            task_name: Which task to run. Pass via kwargs.
                       Options: "violation_detection", "traffic_management",
                                "multi_incident_response"
                       Defaults to "traffic_management".
        """
        self._reset_rubric()

        # Determine task
        task_name = kwargs.get("task_name", "traffic_management")
        actual_seed = seed if seed is not None else 42

        # Reset simulation
        self._sim.reset(seed=actual_seed)
        self._task = get_task(task_name)
        self._current_step = 0
        self._done = False
        self._cumulative_reward = 0.0

        # Set up task
        self._goal_message = self._task.setup(self._sim)

        # Update state
        self._state = TrafficState(
            episode_id=episode_id or str(uuid4()),
            step_count=0,
            task_name=task_name,
            max_steps=self._task.max_steps,
            score=0.0,
        )

        # Build initial observation
        obs = self._build_observation(
            reward=0.0,
            done=False,
            message=self._goal_message,
        )
        return obs

    def step(
        self,
        action: Action,
        timeout_s: Optional[float] = None,
        **kwargs: Any,
    ) -> Observation:
        """Execute one step in the environment.

        Args:
            action: TrafficAction (or dict with action fields)
            timeout_s: Unused
        """
        if self._done:
            return self._build_observation(
                reward=0.0,
                done=True,
                message="Episode is already done. Call reset() to start a new episode.",
            )

        # Some HTTP clients may call /step without preserved reset session context.
        # Auto-initialize to a default task state instead of raising a server error.
        if self._task is None:
            self.reset(seed=self._sim.seed, task_name=self._state.task_name or "traffic_management")

        self._current_step += 1
        self._state.step_count = self._current_step

        # Parse action
        action_result = self._execute_action(action)

        # Inject task-scheduled events
        self._inject_task_events()

        # Advance simulation
        self._sim.tick_step()

        # Compute reward
        step_reward = self._sim.compute_step_reward()
        self._cumulative_reward += step_reward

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

        obs = self._build_observation(
            reward=step_reward,
            done=self._done,
            message=message,
        )
        return obs

    @property
    def state(self) -> State:
        """Return current environment state."""
        return self._state

    def close(self) -> None:
        """Clean up resources."""
        pass  # No external resources to clean up

    # ── Internal Methods ─────────────────────────────────────────

    def _execute_action(self, action: Action) -> str:
        """Parse and execute an agent action."""
        # Handle both TrafficAction objects and raw dicts
        if isinstance(action, dict):
            action_type = action.get("action_type", "noop")
            target = action.get("target_intersection", None)
            params = action.get("parameters", {})
        elif hasattr(action, "action_type"):
            action_type = action.action_type
            target = getattr(action, "target_intersection", None)
            params = getattr(action, "parameters", {})
        else:
            # Try to extract from metadata or model_dump
            try:
                data = action.model_dump() if hasattr(action, "model_dump") else {}
                action_type = data.get("action_type", "noop")
                target = data.get("target_intersection", None)
                params = data.get("parameters", {})
            except Exception:
                return "Invalid action format. Using noop."

        # Parse target coordinates
        row, col = None, None
        if target and isinstance(target, (list, tuple)) and len(target) >= 2:
            row, col = int(target[0]), int(target[1])

        # Execute by type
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

        else:
            return (
                f"Unknown action type: {action_type}. "
                f"Valid: change_signal, adjust_timing, dispatch_emergency, "
                f"reroute_traffic, flag_violation, clear_incident, noop"
            )

    def _inject_task_events(self) -> None:
        """Let the current task inject scheduled events."""
        if isinstance(self._task, ViolationDetectionTask):
            self._task.inject_scheduled_violations(self._sim)
        elif isinstance(self._task, TrafficManagementTask):
            self._task.inject_scheduled_events(self._sim, self._current_step)
        elif isinstance(self._task, MultiIncidentResponseTask):
            self._task.inject_scheduled_events(self._sim, self._current_step)

    def _build_observation(
        self, reward: float, done: bool, message: str
    ) -> TrafficObservation:
        """Build a TrafficObservation from current sim state."""
        obs = TrafficObservation(
            done=done,
            reward=reward,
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
        return obs
