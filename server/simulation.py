"""
CityGrid Traffic Incident Response Environment — Simulation Engine.

Deterministic, tick-based traffic simulation on a 4×4 intersection grid.
All randomness flows through a seeded PRNG for reproducibility.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ═══════════════════════════════════════════════════════════════════
#  Constants
# ═══════════════════════════════════════════════════════════════════

GRID_ROWS = 4
GRID_COLS = 4
QUEUE_CAPACITY = 20           # Max vehicles per approach before "overflow"
SIGNAL_COOLDOWN_TICKS = 3     # Min ticks between signal changes
DEFAULT_GREEN_DURATION = 30   # Default green phase length in ticks
MIN_GREEN_DURATION = 10
MAX_GREEN_DURATION = 60
EMERGENCY_SPEED = 1           # Intersections per tick for emergency vehicles
INCIDENT_ESCALATION_INTERVAL = 5  # Ticks before an unhandled incident worsens
MAX_ESCALATION = 3
VEHICLES_PER_GREEN_TICK = 3   # Vehicles cleared per green signal tick
VEHICLE_ARRIVAL_RATE_BASE = 2 # Base vehicles arriving per intersection per tick
QUEUE_INERTIA_TICKS = 2       # Ticks for congestion to start clearing


# ═══════════════════════════════════════════════════════════════════
#  Data Structures
# ═══════════════════════════════════════════════════════════════════

@dataclass
class Intersection:
    """Represents a single intersection in the grid."""
    row: int
    col: int
    signal_phase: str = "NS_GREEN"
    signal_cooldown: int = 0
    green_duration: int = DEFAULT_GREEN_DURATION
    phase_timer: int = 0           # How long current phase has been active
    ns_queue: int = 0
    ew_queue: int = 0
    vehicles_passed_this_tick: int = 0
    is_blocked: bool = False
    sensor_online: bool = True
    # Rerouting
    reroute_blocked_direction: Optional[str] = None
    reroute_since: int = -1
    # Internal tracking
    _congestion_clearing: int = 0  # Inertia counter

    def to_dict(self) -> dict:
        return {
            "row": self.row,
            "col": self.col,
            "signal_phase": self.signal_phase,
            "signal_cooldown": self.signal_cooldown,
            "green_duration": self.green_duration,
            "ns_queue_length": self.ns_queue,
            "ew_queue_length": self.ew_queue,
            "vehicles_passed_this_tick": self.vehicles_passed_this_tick,
            "is_blocked": self.is_blocked,
            "has_active_incident": self.is_blocked,
            "sensor_online": self.sensor_online,
        }


@dataclass
class SimIncident:
    """An active traffic incident in the simulation."""
    incident_id: str
    incident_type: str
    severity: str
    row: int
    col: int
    started_at: int
    lanes_blocked: int = 1
    emergency_dispatched: bool = False
    emergency_eta: int = -1
    resolved: bool = False
    escalation_level: int = 0
    last_escalation_tick: int = 0

    def to_dict(self) -> dict:
        return {
            "incident_id": self.incident_id,
            "incident_type": self.incident_type,
            "severity": self.severity,
            "location": [self.row, self.col],
            "started_at": self.started_at,
            "lanes_blocked": self.lanes_blocked,
            "emergency_dispatched": self.emergency_dispatched,
            "emergency_eta": self.emergency_eta,
            "resolved": self.resolved,
            "escalation_level": self.escalation_level,
        }


@dataclass
class SimViolation:
    """A traffic violation in the simulation."""
    violation_id: str
    violation_type: str
    row: int
    col: int
    occurred_at: int
    flagged: bool = False
    expires_at: int = 0

    def to_dict(self) -> dict:
        return {
            "violation_id": self.violation_id,
            "violation_type": self.violation_type,
            "location": [self.row, self.col],
            "occurred_at": self.occurred_at,
            "flagged": self.flagged,
            "expires_at": self.expires_at,
        }


@dataclass
class SimEmergencyVehicle:
    """An emergency vehicle in transit."""
    unit_id: str
    unit_type: str
    current_row: int
    current_col: int
    dest_row: int
    dest_col: int
    dispatched_at: int
    eta: int = 0

    def to_dict(self) -> dict:
        return {
            "unit_id": self.unit_id,
            "unit_type": self.unit_type,
            "current_location": [self.current_row, self.current_col],
            "destination": [self.dest_row, self.dest_col],
            "eta": self.eta,
            "dispatched_at": self.dispatched_at,
        }


@dataclass
class SimMetrics:
    """Running metrics for grading."""
    total_throughput: int = 0
    total_wait_ticks: int = 0
    total_vehicles_waited: int = 0
    incidents_resolved: int = 0
    violations_detected: int = 0
    violations_missed: int = 0
    false_flags: int = 0
    collisions: int = 0
    emergency_response_times: list = field(default_factory=list)
    green_wave_hits: int = 0
    green_wave_opportunities: int = 0

    @property
    def avg_wait_time(self) -> float:
        if self.total_vehicles_waited == 0:
            return 0.0
        return self.total_wait_ticks / self.total_vehicles_waited

    @property
    def avg_emergency_response_time(self) -> float:
        if not self.emergency_response_times:
            return 0.0
        return sum(self.emergency_response_times) / len(self.emergency_response_times)

    @property
    def green_wave_score(self) -> float:
        if self.green_wave_opportunities == 0:
            return 0.0
        return self.green_wave_hits / self.green_wave_opportunities

    def to_dict(self) -> dict:
        return {
            "total_throughput": self.total_throughput,
            "avg_wait_time": round(self.avg_wait_time, 2),
            "total_waiting_vehicles": 0,  # Filled by engine
            "max_queue_length": 0,        # Filled by engine
            "active_incidents_count": 0,  # Filled by engine
            "incidents_resolved": self.incidents_resolved,
            "violations_detected": self.violations_detected,
            "violations_missed": self.violations_missed,
            "false_flags": self.false_flags,
            "collisions": self.collisions,
            "emergency_response_time_avg": round(self.avg_emergency_response_time, 2),
            "congestion_ratio": 0.0,      # Filled by engine
            "green_wave_score": round(self.green_wave_score, 2),
        }


# ═══════════════════════════════════════════════════════════════════
#  Simulation Engine
# ═══════════════════════════════════════════════════════════════════

class TrafficSimulation:
    """Deterministic tick-based traffic simulation on a 4×4 grid.

    All randomness uses self.rng (seeded) for full reproducibility.
    """

    def __init__(self, seed: int = 42):
        self.seed = seed
        self.rng = random.Random(seed)
        self.tick = 0
        self.grid: List[List[Intersection]] = []
        self.incidents: List[SimIncident] = []
        self.violations: List[SimViolation] = []
        self.emergency_vehicles: List[SimEmergencyVehicle] = []
        self.reroutes: List[dict] = []
        self.metrics = SimMetrics()
        self._incident_counter = 0
        self._violation_counter = 0
        self._emergency_counter = 0
        self._traffic_multiplier = 1.0  # Rush hour scaling
        self._init_grid()

    def _init_grid(self) -> None:
        """Create a fresh 4×4 grid of intersections."""
        self.grid = []
        for r in range(GRID_ROWS):
            row = []
            for c in range(GRID_COLS):
                # Alternate initial phases for basic coordination
                phase = "NS_GREEN" if (r + c) % 2 == 0 else "EW_GREEN"
                row.append(Intersection(row=r, col=c, signal_phase=phase))
            self.grid.append(row)

    def reset(self, seed: Optional[int] = None) -> None:
        """Full reset of the simulation."""
        if seed is not None:
            self.seed = seed
        self.rng = random.Random(self.seed)
        self.tick = 0
        self.incidents.clear()
        self.violations.clear()
        self.emergency_vehicles.clear()
        self.reroutes.clear()
        self.metrics = SimMetrics()
        self._incident_counter = 0
        self._violation_counter = 0
        self._emergency_counter = 0
        self._traffic_multiplier = 1.0
        self._init_grid()

    # ── Tick / Step ──────────────────────────────────────────────

    def tick_step(self) -> None:
        """Advance the simulation by one tick.

        Order of operations:
        1. Generate new vehicles (arrivals)
        2. Process signal phases → clear queues on green
        3. Track green-wave opportunities
        4. Advance emergency vehicles
        5. Escalate unhandled incidents
        6. Expire old violations
        7. Update cooldowns
        """
        self.tick += 1

        # 1. Vehicle arrivals
        self._generate_traffic()

        # 2. Signal processing → throughput
        self._process_signals()

        # 3. Green wave tracking
        self._track_green_waves()

        # 4. Emergency vehicle movement
        self._advance_emergency_vehicles()

        # 5. Incident escalation
        self._escalate_incidents()

        # 6. Expire violations
        self._expire_violations()

        # 7. Cooldown countdown
        self._tick_cooldowns()

    def _generate_traffic(self) -> None:
        """Generate incoming vehicles at each intersection."""
        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                ix = self.grid[r][c]
                if ix.is_blocked:
                    # Blocked intersections accumulate faster (spillback)
                    ns_arrival = self.rng.randint(1, 3)
                    ew_arrival = self.rng.randint(1, 3)
                else:
                    base = max(1, int(VEHICLE_ARRIVAL_RATE_BASE * self._traffic_multiplier))
                    ns_arrival = self.rng.randint(0, base)
                    ew_arrival = self.rng.randint(0, base)

                # Check rerouting — reduce arrivals from blocked direction
                if ix.reroute_blocked_direction:
                    direction = ix.reroute_blocked_direction
                    if direction in ("north", "south"):
                        ns_arrival = max(0, ns_arrival - 2)
                    elif direction in ("east", "west"):
                        ew_arrival = max(0, ew_arrival - 2)

                # Sensor noise: if offline, we don't update accurately
                # (but vehicles still arrive — just invisible to agent)
                ix.ns_queue = min(ix.ns_queue + ns_arrival, QUEUE_CAPACITY)
                ix.ew_queue = min(ix.ew_queue + ew_arrival, QUEUE_CAPACITY)

                # Track wait times
                if ix.ns_queue > 0:
                    self.metrics.total_wait_ticks += ix.ns_queue
                    self.metrics.total_vehicles_waited += ix.ns_queue
                if ix.ew_queue > 0:
                    self.metrics.total_wait_ticks += ix.ew_queue
                    self.metrics.total_vehicles_waited += ix.ew_queue

    def _process_signals(self) -> None:
        """Process green signals → clear queued vehicles."""
        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                ix = self.grid[r][c]
                ix.vehicles_passed_this_tick = 0

                if ix.is_blocked:
                    # Blocked intersections pass fewer vehicles
                    # depending on escalation of the incident
                    incident = self._get_incident_at(r, c)
                    if incident and incident.escalation_level >= 2:
                        continue  # Fully blocked
                    max_pass = 1  # Partial flow
                else:
                    max_pass = VEHICLES_PER_GREEN_TICK

                if ix.signal_phase == "NS_GREEN":
                    passed = min(ix.ns_queue, max_pass)
                    ix.ns_queue -= passed
                    ix.vehicles_passed_this_tick = passed
                    self.metrics.total_throughput += passed
                elif ix.signal_phase == "EW_GREEN":
                    passed = min(ix.ew_queue, max_pass)
                    ix.ew_queue -= passed
                    ix.vehicles_passed_this_tick = passed
                    self.metrics.total_throughput += passed
                elif ix.signal_phase == "ALL_RED":
                    pass  # No vehicles pass
                elif ix.signal_phase == "ALL_GREEN":
                    # COLLISION! Both directions green
                    self.metrics.collisions += 1

                # Advance phase timer
                ix.phase_timer += 1

    def _track_green_waves(self) -> None:
        """Track vehicles hitting consecutive green signals (N→S direction)."""
        for c in range(GRID_COLS):
            for r in range(GRID_ROWS - 1):
                ix_cur = self.grid[r][c]
                ix_next = self.grid[r + 1][c]
                if ix_cur.vehicles_passed_this_tick > 0:
                    self.metrics.green_wave_opportunities += ix_cur.vehicles_passed_this_tick
                    if ix_next.signal_phase == "NS_GREEN":
                        self.metrics.green_wave_hits += ix_cur.vehicles_passed_this_tick

    def _advance_emergency_vehicles(self) -> None:
        """Move emergency vehicles toward their destinations."""
        resolved_units = []
        for ev in self.emergency_vehicles:
            if ev.eta > 0:
                ev.eta -= EMERGENCY_SPEED
                # Move toward destination
                if ev.current_row < ev.dest_row:
                    ev.current_row += 1
                elif ev.current_row > ev.dest_row:
                    ev.current_row -= 1
                elif ev.current_col < ev.dest_col:
                    ev.current_col += 1
                elif ev.current_col > ev.dest_col:
                    ev.current_col -= 1

            if ev.eta <= 0:
                # Arrived — resolve the incident
                incident = self._get_incident_at(ev.dest_row, ev.dest_col)
                if incident and not incident.resolved:
                    incident.resolved = True
                    self.grid[ev.dest_row][ev.dest_col].is_blocked = False
                    self.metrics.incidents_resolved += 1
                    response_time = self.tick - incident.started_at
                    self.metrics.emergency_response_times.append(response_time)
                resolved_units.append(ev)

        for ev in resolved_units:
            self.emergency_vehicles.remove(ev)

    def _escalate_incidents(self) -> None:
        """Unhandled incidents worsen over time."""
        for incident in self.incidents:
            if incident.resolved:
                continue
            ticks_since_last = self.tick - max(incident.started_at, incident.last_escalation_tick)
            if ticks_since_last >= INCIDENT_ESCALATION_INTERVAL and incident.escalation_level < MAX_ESCALATION:
                incident.escalation_level += 1
                incident.last_escalation_tick = self.tick
                incident.lanes_blocked = min(incident.lanes_blocked + 1, 4)
                # Worsening can trigger secondary effects
                if incident.escalation_level >= 2:
                    # Spill to adjacent intersections
                    self._spillback_congestion(incident.row, incident.col)

    def _spillback_congestion(self, row: int, col: int) -> None:
        """Spread congestion to neighboring intersections."""
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = row + dr, col + dc
            if 0 <= nr < GRID_ROWS and 0 <= nc < GRID_COLS:
                neighbor = self.grid[nr][nc]
                # Add spillback vehicles
                spillback = self.rng.randint(2, 5)
                neighbor.ns_queue = min(neighbor.ns_queue + spillback, QUEUE_CAPACITY)
                neighbor.ew_queue = min(neighbor.ew_queue + spillback, QUEUE_CAPACITY)

    def _expire_violations(self) -> None:
        """Remove expired, unflagged violations."""
        still_active = []
        for v in self.violations:
            if v.flagged:
                still_active.append(v)
            elif self.tick > v.expires_at:
                self.metrics.violations_missed += 1
            else:
                still_active.append(v)
        self.violations = still_active

    def _tick_cooldowns(self) -> None:
        """Decrement signal cooldowns."""
        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                ix = self.grid[r][c]
                if ix.signal_cooldown > 0:
                    ix.signal_cooldown -= 1

    # ── Agent Actions ────────────────────────────────────────────

    def change_signal(self, row: int, col: int, phase: str) -> Tuple[bool, str]:
        """Change the signal phase at an intersection."""
        if not self._valid_coords(row, col):
            return False, f"Invalid coordinates: [{row}, {col}]"

        ix = self.grid[row][col]
        if ix.signal_cooldown > 0:
            return False, f"Signal at [{row},{col}] is on cooldown ({ix.signal_cooldown} ticks remaining)"

        valid_phases = {"NS_GREEN", "EW_GREEN", "ALL_RED"}
        if phase not in valid_phases:
            if phase == "ALL_GREEN":
                # Allow it but it will cause a collision during processing
                ix.signal_phase = phase
                ix.signal_cooldown = SIGNAL_COOLDOWN_TICKS
                ix.phase_timer = 0
                return True, f"WARNING: ALL_GREEN set at [{row},{col}] — collision risk!"
            return False, f"Invalid phase: {phase}. Valid: {valid_phases}"

        ix.signal_phase = phase
        ix.signal_cooldown = SIGNAL_COOLDOWN_TICKS
        ix.phase_timer = 0
        return True, f"Signal at [{row},{col}] changed to {phase}"

    def adjust_timing(self, row: int, col: int, duration: int) -> Tuple[bool, str]:
        """Adjust the green phase duration at an intersection."""
        if not self._valid_coords(row, col):
            return False, f"Invalid coordinates: [{row}, {col}]"
        duration = max(MIN_GREEN_DURATION, min(duration, MAX_GREEN_DURATION))
        self.grid[row][col].green_duration = duration
        return True, f"Green duration at [{row},{col}] set to {duration} ticks"

    def dispatch_emergency(
        self, row: int, col: int, unit_type: str
    ) -> Tuple[bool, str]:
        """Dispatch an emergency vehicle to the target intersection."""
        if not self._valid_coords(row, col):
            return False, f"Invalid coordinates: [{row}, {col}]"

        # Check if there's actually an incident there
        incident = self._get_incident_at(row, col)
        if not incident:
            return False, f"No active incident at [{row},{col}]"
        if incident.emergency_dispatched:
            return False, f"Emergency already dispatched to [{row},{col}]"

        valid_units = {"ambulance", "tow_truck", "fire_truck"}
        if unit_type not in valid_units:
            return False, f"Invalid unit type: {unit_type}. Valid: {valid_units}"

        # Dispatch from nearest edge (simplified)
        self._emergency_counter += 1
        start_row, start_col = 0, 0  # Dispatch from corner
        distance = abs(start_row - row) + abs(start_col - col)
        eta = max(1, distance)

        ev = SimEmergencyVehicle(
            unit_id=f"EMG-{self._emergency_counter:03d}",
            unit_type=unit_type,
            current_row=start_row,
            current_col=start_col,
            dest_row=row,
            dest_col=col,
            dispatched_at=self.tick,
            eta=eta,
        )
        self.emergency_vehicles.append(ev)
        incident.emergency_dispatched = True
        incident.emergency_eta = eta
        return True, f"Dispatched {unit_type} to [{row},{col}], ETA: {eta} ticks"

    def reroute_traffic(self, row: int, col: int, direction: str) -> Tuple[bool, str]:
        """Set up a traffic reroute blocking a direction at an intersection."""
        if not self._valid_coords(row, col):
            return False, f"Invalid coordinates: [{row}, {col}]"
        valid = {"north", "south", "east", "west"}
        if direction not in valid:
            return False, f"Invalid direction: {direction}. Valid: {valid}"

        ix = self.grid[row][col]
        ix.reroute_blocked_direction = direction
        ix.reroute_since = self.tick

        # Update reroutes list
        self.reroutes = [r for r in self.reroutes if r["location"] != [row, col]]
        self.reroutes.append({
            "location": [row, col],
            "blocked_direction": direction,
            "active_since": self.tick,
        })
        return True, f"Reroute set at [{row},{col}]: blocking {direction}"

    def flag_violation(self, violation_id: str) -> Tuple[bool, str]:
        """Flag a detected traffic violation."""
        for v in self.violations:
            if v.violation_id == violation_id:
                if v.flagged:
                    return False, f"Violation {violation_id} already flagged"
                if self.tick > v.expires_at:
                    return False, f"Violation {violation_id} has expired"
                v.flagged = True
                self.metrics.violations_detected += 1
                return True, f"Violation {violation_id} flagged successfully"

        # No matching violation — false flag
        self.metrics.false_flags += 1
        return False, f"No violation found with ID {violation_id} — false flag recorded"

    def clear_incident(self, row: int, col: int) -> Tuple[bool, str]:
        """Manually clear/resolve an incident (only if emergency has arrived)."""
        if not self._valid_coords(row, col):
            return False, f"Invalid coordinates: [{row}, {col}]"

        incident = self._get_incident_at(row, col)
        if not incident:
            return False, f"No active incident at [{row},{col}]"
        if incident.resolved:
            return False, f"Incident at [{row},{col}] already resolved"
        if not incident.emergency_dispatched:
            return False, f"Cannot clear incident without dispatching emergency first"

        # Can only clear if emergency has arrived (eta <= 0)
        if incident.emergency_eta > 0:
            return False, f"Emergency unit hasn't arrived yet (ETA: {incident.emergency_eta})"

        incident.resolved = True
        self.grid[row][col].is_blocked = False
        self.metrics.incidents_resolved += 1
        response_time = self.tick - incident.started_at
        self.metrics.emergency_response_times.append(response_time)
        return True, f"Incident at [{row},{col}] cleared"

    # ── Event Injection (used by tasks) ──────────────────────────

    def inject_incident(
        self, row: int, col: int, incident_type: str, severity: str
    ) -> SimIncident:
        """Inject an incident at the given intersection."""
        self._incident_counter += 1
        lanes = {"minor": 1, "major": 2, "critical": 3}.get(severity, 1)
        incident = SimIncident(
            incident_id=f"INC-{self._incident_counter:03d}",
            incident_type=incident_type,
            severity=severity,
            row=row,
            col=col,
            started_at=self.tick,
            lanes_blocked=lanes,
            last_escalation_tick=self.tick,
        )
        self.incidents.append(incident)
        self.grid[row][col].is_blocked = True
        return incident

    def inject_violation(
        self, row: int, col: int, violation_type: str, ttl: int = 8
    ) -> SimViolation:
        """Inject a violation that must be flagged within ttl ticks."""
        self._violation_counter += 1
        violation = SimViolation(
            violation_id=f"VIO-{self._violation_counter:03d}",
            violation_type=violation_type,
            row=row,
            col=col,
            occurred_at=self.tick,
            expires_at=self.tick + ttl,
        )
        self.violations.append(violation)
        return violation

    def set_traffic_multiplier(self, mult: float) -> None:
        """Set the traffic arrival rate multiplier (rush hour = 2.0+)."""
        self._traffic_multiplier = max(0.5, min(mult, 4.0))

    def disable_sensors(self, locations: List[Tuple[int, int]]) -> None:
        """Disable loop detectors at specified intersections."""
        for r, c in locations:
            if self._valid_coords(r, c):
                self.grid[r][c].sensor_online = False

    # ── Observation Helpers ──────────────────────────────────────

    def get_grid_state(self) -> List[List[dict]]:
        """Get the grid state, respecting sensor online status."""
        result = []
        for r in range(GRID_ROWS):
            row_data = []
            for c in range(GRID_COLS):
                ix = self.grid[r][c]
                d = ix.to_dict()
                # If sensor is offline, mask queue data
                if not ix.sensor_online:
                    d["ns_queue_length"] = -1  # Unknown
                    d["ew_queue_length"] = -1  # Unknown
                row_data.append(d)
            result.append(row_data)
        return result

    def get_active_incidents(self) -> List[dict]:
        return [i.to_dict() for i in self.incidents if not i.resolved]

    def get_pending_violations(self) -> List[dict]:
        return [v.to_dict() for v in self.violations if not v.flagged and self.tick <= v.expires_at]

    def get_emergency_vehicles(self) -> List[dict]:
        return [ev.to_dict() for ev in self.emergency_vehicles]

    def get_metrics_dict(self) -> dict:
        d = self.metrics.to_dict()
        # Fill in live grid data
        total_waiting = 0
        max_q = 0
        congested = 0
        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                ix = self.grid[r][c]
                total_waiting += ix.ns_queue + ix.ew_queue
                max_q = max(max_q, ix.ns_queue, ix.ew_queue)
                if ix.ns_queue > QUEUE_CAPACITY * 0.7 or ix.ew_queue > QUEUE_CAPACITY * 0.7:
                    congested += 1
        d["total_waiting_vehicles"] = total_waiting
        d["max_queue_length"] = max_q
        d["active_incidents_count"] = len([i for i in self.incidents if not i.resolved])
        d["congestion_ratio"] = round(congested / (GRID_ROWS * GRID_COLS), 3)
        return d

    def compute_step_reward(self) -> float:
        """Compute the composite reward for this tick.

        Returns value in [-1.0, 1.0].
        """
        # Collision override
        if self.metrics.collisions > 0:
            # Check if collision happened THIS tick
            collision_this_tick = False
            for r in range(GRID_ROWS):
                for c in range(GRID_COLS):
                    if self.grid[r][c].signal_phase == "ALL_GREEN":
                        collision_this_tick = True
            if collision_this_tick:
                return -1.0

        # Throughput component (0-1)
        max_possible = GRID_ROWS * GRID_COLS * VEHICLES_PER_GREEN_TICK
        tick_throughput = sum(
            self.grid[r][c].vehicles_passed_this_tick
            for r in range(GRID_ROWS)
            for c in range(GRID_COLS)
        )
        throughput_ratio = min(tick_throughput / max(max_possible * 0.5, 1), 1.0)

        # Wait time component (0-1, lower wait = higher reward)
        total_queue = sum(
            self.grid[r][c].ns_queue + self.grid[r][c].ew_queue
            for r in range(GRID_ROWS)
            for c in range(GRID_COLS)
        )
        max_total_queue = GRID_ROWS * GRID_COLS * QUEUE_CAPACITY * 2
        wait_score = 1.0 - min(total_queue / max(max_total_queue * 0.5, 1), 1.0)

        # Dispatch score (0-1)
        active_incidents = [i for i in self.incidents if not i.resolved]
        if active_incidents:
            dispatched = sum(1 for i in active_incidents if i.emergency_dispatched)
            dispatch_ratio = dispatched / len(active_incidents)
        else:
            dispatch_ratio = 1.0  # No incidents = perfect

        # Reroute effectiveness (0-1)
        reroute_score = 0.0
        if self.reroutes:
            # Check if rerouted intersections near incidents
            for rt in self.reroutes:
                loc = rt["location"]
                for inc in active_incidents:
                    dist = abs(loc[0] - inc.row) + abs(loc[1] - inc.col)
                    if dist <= 2:
                        reroute_score += 0.5
            reroute_score = min(reroute_score, 1.0)
        elif not active_incidents:
            reroute_score = 1.0

        # Safety bonus (0-1)
        safety = 1.0 if self.metrics.collisions == 0 else 0.0

        # Composite
        reward = (
            0.35 * throughput_ratio
            + 0.25 * wait_score
            + 0.20 * dispatch_ratio
            + 0.10 * reroute_score
            + 0.10 * safety
        )
        return round(min(max(reward, -1.0), 1.0), 4)

    # ── Helpers ──────────────────────────────────────────────────

    def _valid_coords(self, row: int, col: int) -> bool:
        return 0 <= row < GRID_ROWS and 0 <= col < GRID_COLS

    def _get_incident_at(self, row: int, col: int) -> Optional[SimIncident]:
        for inc in self.incidents:
            if inc.row == row and inc.col == col and not inc.resolved:
                return inc
        return None
