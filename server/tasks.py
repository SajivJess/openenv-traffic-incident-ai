"""
CityGrid Traffic Incident Response — Task Definitions & Graders.

Each task defines:
  - setup(): inject events into the simulation for this episode
  - grade(): return a score in [0.0, 1.0] based on agent performance
  - max_steps: episode length

Tasks are deterministic when given the same seed.
"""

from __future__ import annotations

from typing import List, Tuple

from .simulation import (
    GRID_COLS,
    GRID_ROWS,
    QUEUE_CAPACITY,
    TrafficSimulation,
)


class BaseTask:
    """Base class for all tasks."""

    name: str = "base"
    difficulty: str = "easy"
    description: str = ""
    max_steps: int = 20

    def setup(self, sim: TrafficSimulation) -> str:
        """Set up the task in the simulation. Returns a goal message."""
        raise NotImplementedError

    def grade(self, sim: TrafficSimulation) -> float:
        """Grade the agent's performance. Returns score in [0.0, 1.0]."""
        raise NotImplementedError

    def get_info(self) -> dict:
        return {
            "name": self.name,
            "difficulty": self.difficulty,
            "description": self.description,
            "max_steps": self.max_steps,
        }


class ViolationDetectionTask(BaseTask):
    """EASY: Detect and flag pre-planted traffic violations.

    5 violations are planted across the grid at known time steps.
    The agent must observe violations in the observation and flag them
    using the flag_violation action before they expire.

    Score = (correctly_flagged / total_violations) - 0.1 * false_flags
    """

    name = "violation_detection"
    difficulty = "easy"
    description = (
        "Detect and flag 5 traffic violations in a calm grid. "
        "Violations appear in the 'pending_violations' field of observations. "
        "Use the 'flag_violation' action with the violation_id to flag them. "
        "Violations expire after a few ticks — flag them quickly!"
    )
    max_steps = 20

    def __init__(self):
        self._total_violations = 5
        self._violation_schedule: List[Tuple[int, int, int, str]] = []

    def setup(self, sim: TrafficSimulation) -> str:
        """Plant 5 violations at predetermined ticks and locations."""
        # Deterministic placement using sim's RNG
        violation_types = ["red_light", "speeding", "wrong_way", "illegal_turn", "red_light"]
        self._violation_schedule = []

        for i in range(self._total_violations):
            tick = 1 + i * 3  # Violations at ticks 1, 4, 7, 10, 13
            row = sim.rng.randint(0, GRID_ROWS - 1)
            col = sim.rng.randint(0, GRID_COLS - 1)
            vtype = violation_types[i]
            self._violation_schedule.append((tick, row, col, vtype))

        return (
            f"TASK: Violation Detection (Easy)\n"
            f"Objective: Detect and flag {self._total_violations} traffic violations.\n"
            f"Violations will appear in your observations. Use 'flag_violation' action "
            f"with the violation_id before they expire.\n"
            f"Max steps: {self.max_steps}"
        )

    def inject_scheduled_violations(self, sim: TrafficSimulation) -> None:
        """Call this each tick to inject violations at scheduled times."""
        for tick, row, col, vtype in self._violation_schedule:
            if sim.tick == tick:
                sim.inject_violation(row, col, vtype, ttl=6)

    def grade(self, sim: TrafficSimulation) -> float:
        """Score = flagged/total - 0.1*false_flags, clamped to [0, 1]."""
        flagged = sim.metrics.violations_detected
        false_flags = sim.metrics.false_flags
        score = (flagged / max(self._total_violations, 1)) - 0.1 * false_flags
        return round(max(0.0, min(1.0, score)), 4)


class TrafficManagementTask(BaseTask):
    """MEDIUM: Optimize signal timing during rush hour congestion.

    Traffic multiplier increases to simulate rush hour.
    Two minor incidents are injected mid-episode.
    Agent must balance throughput, wait times, and incident response.

    Score = 0.40*throughput + 0.30*wait_time + 0.20*incident_handling + 0.10*congestion
    """

    name = "traffic_management"
    difficulty = "medium"
    description = (
        "Manage traffic signals during a rush-hour surge. "
        "Traffic volume doubles at step 5, and two incidents occur at steps 10 and 20. "
        "Optimize signal timing, dispatch emergency services, and maintain flow. "
        "Use change_signal, adjust_timing, dispatch_emergency, and reroute_traffic actions."
    )
    max_steps = 40

    def __init__(self):
        self._incident_schedule: List[Tuple[int, int, int, str, str]] = []
        self._baseline_throughput = 0

    def setup(self, sim: TrafficSimulation) -> str:
        """Configure rush hour and schedule incidents."""
        # Baseline: estimate throughput without any intervention
        self._baseline_throughput = self.max_steps * GRID_ROWS * GRID_COLS * 1.5

        # Deterministic incident placement
        r1, c1 = sim.rng.randint(0, 3), sim.rng.randint(0, 3)
        r2, c2 = sim.rng.randint(0, 3), sim.rng.randint(0, 3)
        while (r2, c2) == (r1, c1):
            r2, c2 = sim.rng.randint(0, 3), sim.rng.randint(0, 3)

        self._incident_schedule = [
            (10, r1, c1, "accident", "minor"),
            (20, r2, c2, "breakdown", "major"),
        ]

        return (
            f"TASK: Traffic Management (Medium)\n"
            f"Objective: Optimize traffic flow during rush hour.\n"
            f"Traffic will increase at step 5. Two incidents will occur.\n"
            f"Manage signals, dispatch emergencies, and keep traffic flowing.\n"
            f"Max steps: {self.max_steps}"
        )

    def inject_scheduled_events(self, sim: TrafficSimulation, step: int) -> None:
        """Inject rush hour and incidents at scheduled steps."""
        if step == 5:
            sim.set_traffic_multiplier(2.0)

        for sched_step, r, c, itype, severity in self._incident_schedule:
            if step == sched_step:
                sim.inject_incident(r, c, itype, severity)

    def grade(self, sim: TrafficSimulation) -> float:
        """Composite score: throughput + wait_time + incident_handling + congestion."""
        # Throughput (0-1)
        throughput_ratio = min(
            sim.metrics.total_throughput / max(self._baseline_throughput * 0.6, 1), 1.0
        )

        # Wait time (0-1, lower = better)
        max_acceptable_wait = 8.0  # ticks
        wait_score = max(0.0, 1.0 - sim.metrics.avg_wait_time / max_acceptable_wait)

        # Incident handling (0-1)
        total_incidents = len(self._incident_schedule)
        if total_incidents > 0:
            resolved = sim.metrics.incidents_resolved
            incident_score = resolved / total_incidents
        else:
            incident_score = 1.0

        # Congestion (0-1)
        total_q = sum(
            sim.grid[r][c].ns_queue + sim.grid[r][c].ew_queue
            for r in range(GRID_ROWS)
            for c in range(GRID_COLS)
        )
        max_q = GRID_ROWS * GRID_COLS * QUEUE_CAPACITY * 2
        congestion_score = max(0.0, 1.0 - total_q / (max_q * 0.5))

        score = (
            0.40 * throughput_ratio
            + 0.30 * wait_score
            + 0.20 * incident_score
            + 0.10 * congestion_score
        )
        return round(max(0.0, min(1.0, score)), 4)


class MultiIncidentResponseTask(BaseTask):
    """HARD: Handle multiple simultaneous crises with degraded sensors.

    Timeline:
    - Step 1:  Major accident at a central intersection
    - Step 5:  40% of sensors go offline
    - Step 10: Emergency vehicle needs priority corridor
    - Step 15: Secondary accident at another location
    - Step 20: 3 violations appear simultaneously
    - Step 30: Critical pile-up if first accident unresolved

    Score = 0.25*incident + 0.25*emergency_response + 0.25*throughput + 0.25*safety
    """

    name = "multi_incident_response"
    difficulty = "hard"
    description = (
        "Handle a cascading crisis: multiple accidents, sensor failures, "
        "emergency dispatches, and traffic violations — all at once. "
        "40% of your sensors will go offline. You must infer conditions "
        "from adjacent intersections and manage resources carefully. "
        "Priority: Safety > Emergency Response > Traffic Flow."
    )
    max_steps = 60

    def __init__(self):
        self._total_incidents = 3
        self._total_violations = 3
        self._offline_sensors: List[Tuple[int, int]] = []
        self._incident_schedule: List[Tuple[int, int, int, str, str]] = []
        self._violation_schedule: List[Tuple[int, int, int, str]] = []

    def setup(self, sim: TrafficSimulation) -> str:
        """Set up the cascading crisis timeline."""
        # Rush hour throughout
        sim.set_traffic_multiplier(2.5)

        # Deterministic locations using sim's RNG
        # Incident 1: central
        r1, c1 = 1 + sim.rng.randint(0, 1), 1 + sim.rng.randint(0, 1)
        # Incident 2: different quadrant
        r2 = (r1 + 2) % GRID_ROWS
        c2 = (c1 + 2) % GRID_COLS
        # Incident 3: edge
        r3 = sim.rng.choice([0, GRID_ROWS - 1])
        c3 = sim.rng.randint(0, GRID_COLS - 1)

        self._incident_schedule = [
            (1, r1, c1, "accident", "major"),
            (15, r2, c2, "accident", "minor"),
            (30, r1, c1, "accident", "critical"),  # Escalation if unresolved
        ]

        # 40% sensors offline at step 5
        all_coords = [(r, c) for r in range(GRID_ROWS) for c in range(GRID_COLS)]
        sim.rng.shuffle(all_coords)
        num_offline = int(0.4 * len(all_coords))
        self._offline_sensors = all_coords[:num_offline]

        # 3 violations at step 20
        self._violation_schedule = []
        for i in range(3):
            vr = sim.rng.randint(0, GRID_ROWS - 1)
            vc = sim.rng.randint(0, GRID_COLS - 1)
            vtypes = ["red_light", "speeding", "wrong_way"]
            self._violation_schedule.append((20, vr, vc, vtypes[i]))

        return (
            f"TASK: Multi-Incident Response (Hard)\n"
            f"Objective: Manage a cascading crisis across the city grid.\n"
            f"Timeline of events:\n"
            f"  Step 1:  Major accident at [{r1},{c1}]\n"
            f"  Step 5:  40% of sensors go offline\n"
            f"  Step 15: Secondary accident at [{r2},{c2}]\n"
            f"  Step 20: 3 simultaneous violations appear\n"
            f"  Step 30: Situation escalates if first accident unresolved\n"
            f"Priority: Safety > Emergency Response > Traffic Flow\n"
            f"Max steps: {self.max_steps}"
        )

    def inject_scheduled_events(self, sim: TrafficSimulation, step: int) -> None:
        """Inject events according to the crisis timeline."""
        # Incidents
        for sched_step, r, c, itype, severity in self._incident_schedule:
            if step == sched_step:
                # For step 30 escalation, only inject if first isn't resolved
                if sched_step == 30:
                    existing = sim._get_incident_at(r, c)
                    if existing and not existing.resolved:
                        existing.escalation_level = 3
                        existing.severity = "critical"
                        existing.lanes_blocked = 4
                    elif not existing:
                        sim.inject_incident(r, c, itype, severity)
                else:
                    sim.inject_incident(r, c, itype, severity)

        # Sensor failures at step 5
        if step == 5:
            sim.disable_sensors(self._offline_sensors)

        # Violations at step 20
        for sched_step, vr, vc, vtype in self._violation_schedule:
            if step == sched_step:
                sim.inject_violation(vr, vc, vtype, ttl=10)

    def grade(self, sim: TrafficSimulation) -> float:
        """Composite score across all crisis dimensions."""
        # Incident response (0-1)
        total_incidents = len([i for i in sim.incidents if not i.resolved or i.resolved])
        if total_incidents > 0:
            resolved = sim.metrics.incidents_resolved
            incident_score = min(resolved / max(self._total_incidents, 1), 1.0)
        else:
            incident_score = 0.0

        # Emergency response time (0-1, faster = better)
        if sim.metrics.emergency_response_times:
            avg_rt = sim.metrics.avg_emergency_response_time
            # Target: respond in 5 ticks or less
            response_score = max(0.0, 1.0 - avg_rt / 15.0)
        else:
            response_score = 0.0  # No dispatches = 0

        # Throughput (0-1)
        max_possible = self.max_steps * GRID_ROWS * GRID_COLS * 1.5
        throughput_score = min(
            sim.metrics.total_throughput / max(max_possible * 0.3, 1), 1.0
        )

        # Safety (0-1): collisions, violations missed
        safety_deductions = (
            0.3 * min(sim.metrics.collisions, 3)
            + 0.1 * sim.metrics.violations_missed
        )
        safety_score = max(0.0, 1.0 - safety_deductions)

        # Violation bonus
        if self._total_violations > 0:
            violation_bonus = sim.metrics.violations_detected / self._total_violations
        else:
            violation_bonus = 0.0

        score = (
            0.25 * incident_score
            + 0.25 * response_score
            + 0.20 * throughput_score
            + 0.20 * safety_score
            + 0.10 * violation_bonus
        )
        return round(max(0.0, min(1.0, score)), 4)


class DynamicScenarioTask(BaseTask):
    """TASK: Custom scenario generated by ScenarioArchitect.

    Handles all event types robustly with graceful error handling
    for malformed LLM-generated configurations.
    """

    name = "dynamic_scenario"
    difficulty = "variable"
    description = "A crisis scenario dynamically generated by an LLM based on performance history."
    max_steps = 60

    # All recognized event types
    _INCIDENT_TYPES = {"accident", "breakdown", "road_work"}
    _ALL_EVENT_TYPES = {"accident", "breakdown", "road_work", "sensor_failure", "violation", "rush_hour"}

    def __init__(self, config: dict = None):
        self.config = config or {"scenario_name": "Default Dynamic Crisis", "events": []}
        self.max_steps = self.config.get("time_limit", 60)
        # Sanitize events list
        raw_events = self.config.get("events", [])
        self._events = raw_events if isinstance(raw_events, list) else []

    def setup(self, sim: TrafficSimulation) -> str:
        sim.set_traffic_multiplier(self.config.get("traffic_multiplier", 1.5))
        return (
            f"DYNAMIC TASK: {self.config.get('scenario_name', 'Unknown')}\n"
            f"Description: {self.config.get('description', 'No description.')}\n"
            f"Max steps: {self.max_steps}"
        )

    def _clamp_coord(self, val: int) -> int:
        """Clamp a coordinate to valid grid range."""
        return max(0, min(val, 3))

    def inject_scheduled_events(self, sim: TrafficSimulation, step: int) -> None:
        """Inject events with full type coverage and error handling."""
        for event in self._events:
            # Validate required fields
            if not isinstance(event, dict):
                continue
            if "step" not in event or "type" not in event:
                print(f"  ⚠ Skipping malformed event (missing step/type): {event}")
                continue

            try:
                event_step = int(event["step"])
            except (ValueError, TypeError):
                print(f"  ⚠ Skipping event with invalid step: {event}")
                continue

            if event_step != step:
                continue

            event_type = event["type"]

            # ── Incident types: accident, breakdown, road_work ──
            if event_type in self._INCIDENT_TYPES:
                loc = event.get("location")
                if not loc or not isinstance(loc, (list, tuple)) or len(loc) < 2:
                    print(f"  ⚠ Skipping {event_type} event (missing/invalid location): {event}")
                    continue
                try:
                    r = self._clamp_coord(int(loc[0]))
                    c = self._clamp_coord(int(loc[1]))
                except (ValueError, TypeError):
                    print(f"  ⚠ Skipping {event_type} event (bad coordinates): {event}")
                    continue
                severity = event.get("severity", "minor")
                if severity not in ("minor", "major", "critical"):
                    severity = "minor"
                sim.inject_incident(r, c, event_type, severity)

            # ── Sensor failure ──
            elif event_type == "sensor_failure":
                locations = event.get("locations", [])
                if not isinstance(locations, list):
                    print(f"  ⚠ Skipping sensor_failure (invalid locations): {event}")
                    continue
                valid_locs = []
                for loc in locations:
                    if isinstance(loc, (list, tuple)) and len(loc) >= 2:
                        try:
                            valid_locs.append((
                                self._clamp_coord(int(loc[0])),
                                self._clamp_coord(int(loc[1])),
                            ))
                        except (ValueError, TypeError):
                            continue
                if valid_locs:
                    sim.disable_sensors(valid_locs)

            # ── Violation ──
            elif event_type == "violation":
                loc = event.get("location")
                if not loc or not isinstance(loc, (list, tuple)) or len(loc) < 2:
                    print(f"  ⚠ Skipping violation event (missing location): {event}")
                    continue
                try:
                    r = self._clamp_coord(int(loc[0]))
                    c = self._clamp_coord(int(loc[1]))
                except (ValueError, TypeError):
                    print(f"  ⚠ Skipping violation event (bad coordinates): {event}")
                    continue
                vtype = event.get("violation_type", "red_light")
                if vtype not in ("red_light", "speeding", "wrong_way", "illegal_turn"):
                    vtype = "red_light"
                ttl = int(event.get("ttl", 8))
                sim.inject_violation(r, c, vtype, ttl=ttl)

            # ── Rush hour ──
            elif event_type == "rush_hour":
                multiplier = event.get("multiplier", 2.0)
                try:
                    multiplier = float(multiplier)
                except (ValueError, TypeError):
                    multiplier = 2.0
                sim.set_traffic_multiplier(multiplier)

            # ── Unrecognized type ──
            else:
                print(f"  ⚠ Skipping unrecognized event type '{event_type}': {event}")

    def grade(self, sim: TrafficSimulation) -> float:
        """Generic multi-objective grader for dynamic scenarios."""
        total_incidents = len(sim.incidents)
        resolved = sim.metrics.incidents_resolved
        incident_score = resolved / max(total_incidents, 1) if total_incidents > 0 else 1.0

        throughput_score = min(sim.metrics.total_throughput / (self.max_steps * 10), 1.0)
        safety_score = max(0.0, 1.0 - (0.3 * sim.metrics.collisions))

        violation_score = 0.0
        total_violations = sim.metrics.violations_detected + sim.metrics.violations_missed
        if total_violations > 0:
            violation_score = sim.metrics.violations_detected / total_violations

        return round(
            0.35 * incident_score
            + 0.25 * throughput_score
            + 0.25 * safety_score
            + 0.15 * violation_score,
            4,
        )


# ── Task Registry ────────────────────────────────────────────────

TASKS = {
    "violation_detection": ViolationDetectionTask,
    "traffic_management": TrafficManagementTask,
    "multi_incident_response": MultiIncidentResponseTask,
    "dynamic_scenario": DynamicScenarioTask,
}


def get_task(task_name: str, config: dict = None) -> BaseTask:
    """Get a task instance by name."""
    if task_name not in TASKS:
        available = ", ".join(TASKS.keys())
        raise ValueError(f"Unknown task: {task_name}. Available: {available}")
    
    if task_name == "dynamic_scenario":
        return DynamicScenarioTask(config=config)
    return TASKS[task_name]()


def list_tasks() -> list:
    """List all available tasks with metadata."""
    return [TASKS[name]().get_info() for name in TASKS]
