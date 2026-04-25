"""
Traffic Incident Response Environment — Pydantic Models.

Defines the typed Action, Observation, and supporting data models
for the CityGrid Traffic Incident Response OpenEnv environment.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field

# ── Try openenv imports (in-repo or pip) ──────────────────────────
try:
    from openenv.core.env_server.types import Action, Observation, State
except ImportError:
    from openenv.core.env_server.types import Action, Observation, State


# ═══════════════════════════════════════════════════════════════════
#  Enums
# ═══════════════════════════════════════════════════════════════════

class SignalPhase(str, Enum):
    """Possible traffic signal phases at an intersection."""
    NS_GREEN = "NS_GREEN"       # North-South green, East-West red
    EW_GREEN = "EW_GREEN"       # East-West green, North-South red
    ALL_RED = "ALL_RED"          # All directions red (clearance)
    ALL_GREEN = "ALL_GREEN"     # INVALID — causes collisions


class IncidentType(str, Enum):
    ACCIDENT = "accident"
    BREAKDOWN = "breakdown"
    ROAD_WORK = "road_work"


class IncidentSeverity(str, Enum):
    MINOR = "minor"         # Partial lane blockage
    MAJOR = "major"         # Full lane blockage
    CRITICAL = "critical"   # Multi-lane, cascading


class EmergencyUnitType(str, Enum):
    AMBULANCE = "ambulance"
    TOW_TRUCK = "tow_truck"
    FIRE_TRUCK = "fire_truck"


class ViolationType(str, Enum):
    RED_LIGHT = "red_light"
    SPEEDING = "speeding"
    WRONG_WAY = "wrong_way"
    ILLEGAL_TURN = "illegal_turn"


class ActionType(str, Enum):
    CHANGE_SIGNAL = "change_signal"
    ADJUST_TIMING = "adjust_timing"
    DISPATCH_EMERGENCY = "dispatch_emergency"
    REROUTE_TRAFFIC = "reroute_traffic"
    FLAG_VIOLATION = "flag_violation"
    CLEAR_INCIDENT = "clear_incident"
    NOOP = "noop"


class RerouteDirection(str, Enum):
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"


# ═══════════════════════════════════════════════════════════════════
#  Coalition Models
# ═══════════════════════════════════════════════════════════════════

class CoalitionRequest(BaseModel):
    """Request from one agent to another to form a coalition."""
    sender_id: str = Field(description="ID of the agent sending the request")
    reason: str = Field(description="Reason for the coalition request")
    partial_state: Dict[str, Any] = Field(description="Shared partial state view")
    timestamp: int = Field(description="Time step when request was sent")


class CoalitionResponse(BaseModel):
    """Response to a coalition request."""
    responder_id: str = Field(description="ID of the agent responding")
    accepted: bool = Field(description="Whether the coalition was formed")
    message: str = Field(description="Negotiation message")
    negotiated_resource_allocation: Dict[str, Any] = Field(default_factory=dict)


# ═══════════════════════════════════════════════════════════════════
#  Sub-models (used inside Observation)
# ═══════════════════════════════════════════════════════════════════

class IntersectionState(BaseModel):
    """State of a single intersection in the grid."""
    model_config = ConfigDict(extra="forbid")

    row: int = Field(description="Row index in the grid (0-based)")
    col: int = Field(description="Column index in the grid (0-based)")
    signal_phase: str = Field(description="Current signal phase")
    signal_cooldown: int = Field(
        default=0,
        description="Ticks remaining before signal can be changed again",
    )
    green_duration: int = Field(
        default=30, description="Current green phase duration in ticks"
    )
    # Sensor data (realistic: loop detectors give counts, not GPS)
    ns_queue_length: int = Field(
        default=0, description="Vehicles waiting on North-South approach"
    )
    ew_queue_length: int = Field(
        default=0, description="Vehicles waiting on East-West approach"
    )
    # Throughput tracking
    vehicles_passed_this_tick: int = Field(
        default=0, description="Vehicles that cleared the intersection this tick"
    )
    is_blocked: bool = Field(
        default=False, description="Whether the intersection is blocked by an incident"
    )
    has_active_incident: bool = Field(
        default=False, description="Whether there is an unresolved incident here"
    )
    # Sensor health
    sensor_online: bool = Field(
        default=True, description="Whether loop detector is operational"
    )


class Incident(BaseModel):
    """An active traffic incident."""
    model_config = ConfigDict(extra="forbid")

    incident_id: str = Field(description="Unique incident identifier")
    incident_type: str = Field(description="Type of incident")
    severity: str = Field(description="Severity level")
    location: List[int] = Field(description="[row, col] grid coordinates")
    started_at: int = Field(description="Time step when incident started")
    lanes_blocked: int = Field(default=1, description="Number of lanes blocked")
    emergency_dispatched: bool = Field(
        default=False, description="Whether emergency unit has been dispatched"
    )
    emergency_eta: int = Field(
        default=-1, description="ETA of emergency unit (-1 if not dispatched)"
    )
    resolved: bool = Field(default=False, description="Whether incident is resolved")
    escalation_level: int = Field(
        default=0, description="How much the incident has worsened (0-3)"
    )


class Violation(BaseModel):
    """A traffic violation to be detected and flagged."""
    model_config = ConfigDict(extra="forbid")

    violation_id: str = Field(description="Unique violation identifier")
    violation_type: str = Field(description="Type of violation")
    location: List[int] = Field(description="[row, col] grid coordinates")
    occurred_at: int = Field(description="Time step when violation occurred")
    flagged: bool = Field(default=False, description="Whether agent has flagged it")
    expires_at: int = Field(
        description="Time step after which violation can no longer be flagged"
    )


class EmergencyVehicle(BaseModel):
    """An emergency vehicle dispatched to an incident."""
    model_config = ConfigDict(extra="forbid")

    unit_id: str = Field(description="Unique unit identifier")
    unit_type: str = Field(description="Type of emergency unit")
    current_location: List[int] = Field(description="Current [row, col]")
    destination: List[int] = Field(description="Target [row, col]")
    eta: int = Field(description="Estimated ticks until arrival")
    dispatched_at: int = Field(description="Time step when dispatched")


class RerouteInfo(BaseModel):
    """Active traffic reroute at an intersection."""
    model_config = ConfigDict(extra="forbid")

    location: List[int] = Field(description="[row, col] of reroute")
    blocked_direction: str = Field(description="Direction that is blocked/diverted")
    active_since: int = Field(description="Time step when reroute was activated")


class GlobalMetrics(BaseModel):
    """Aggregate performance metrics across the entire grid."""
    model_config = ConfigDict(extra="forbid")

    total_throughput: int = Field(
        default=0, description="Total vehicles that have cleared intersections"
    )
    avg_wait_time: float = Field(
        default=0.0, description="Average ticks a vehicle waits at intersections"
    )
    total_waiting_vehicles: int = Field(
        default=0, description="Total vehicles currently queued across all intersections"
    )
    max_queue_length: int = Field(
        default=0, description="Longest queue at any single intersection"
    )
    active_incidents_count: int = Field(
        default=0, description="Number of unresolved incidents"
    )
    incidents_resolved: int = Field(
        default=0, description="Number of incidents resolved this episode"
    )
    violations_detected: int = Field(
        default=0, description="Number of violations correctly flagged"
    )
    violations_missed: int = Field(
        default=0, description="Number of violations that expired unflagged"
    )
    false_flags: int = Field(
        default=0, description="Number of incorrect violation flags"
    )
    collisions: int = Field(
        default=0, description="Number of signal-induced collisions"
    )
    emergency_response_time_avg: float = Field(
        default=0.0, description="Average ticks for emergency units to reach incidents"
    )
    congestion_ratio: float = Field(
        default=0.0,
        description="Fraction of intersections with queue > capacity threshold",
    )
    green_wave_score: float = Field(
        default=0.0,
        description="Fraction of vehicles hitting consecutive green signals",
    )


# ═══════════════════════════════════════════════════════════════════
#  Core OpenEnv Models
# ═══════════════════════════════════════════════════════════════════

class TrafficAction(Action):
    """Action the agent can take in the traffic environment.

    action_type: one of change_signal, adjust_timing, dispatch_emergency,
                 reroute_traffic, flag_violation, clear_incident, noop
    target_intersection: [row, col] coordinates (required for most actions)
    parameters: action-specific parameters dict
    """

    action_type: str = Field(
        description=(
            "Type of action: change_signal | adjust_timing | dispatch_emergency "
            "| reroute_traffic | flag_violation | clear_incident | noop"
        )
    )
    target_intersection: Optional[List[int]] = Field(
        default=None,
        description="[row, col] grid coordinates of target intersection",
    )
    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Action-specific parameters",
    )


class TrafficObservation(Observation):
    """Observation returned to the agent after each step.

    Contains the full grid state, active incidents, pending violations,
    emergency vehicles, active reroutes, and aggregate metrics.
    """

    time_step: int = Field(default=0, description="Current simulation tick")
    task_name: str = Field(default="", description="Name of the current task")
    grid_state: List[List[dict]] = Field(
        default_factory=list,
        description="4x4 grid of IntersectionState dicts",
    )
    active_incidents: List[dict] = Field(
        default_factory=list, description="Currently active incidents"
    )
    pending_violations: List[dict] = Field(
        default_factory=list, description="Violations available to flag"
    )
    emergency_vehicles: List[dict] = Field(
        default_factory=list, description="Dispatched emergency vehicles"
    )
    active_reroutes: List[dict] = Field(
        default_factory=list, description="Active traffic reroutes"
    )
    global_metrics: dict = Field(
        default_factory=dict, description="Aggregate performance metrics"
    )
    message: str = Field(default="", description="Human-readable status message")
    available_actions: List[str] = Field(
        default_factory=lambda: [
            "change_signal", "adjust_timing", "dispatch_emergency",
            "reroute_traffic", "flag_violation", "clear_incident", "noop",
        ],
        description="List of valid action types",
    )
    # Multi-agent / Coalition fields
    coalition_requests: List[CoalitionRequest] = Field(default_factory=list)
    coalition_responses: List[CoalitionResponse] = Field(default_factory=list)
    agent_id: str = Field(default="coordinator", description="ID of the agent this observation is for")


class TrafficState(State):
    """Extended state for the traffic environment."""

    task_name: str = Field(default="", description="Current task being run")
    max_steps: int = Field(default=40, description="Maximum steps for this episode")
    score: float = Field(default=0.0, description="Current grader score (0.0-1.0)")
