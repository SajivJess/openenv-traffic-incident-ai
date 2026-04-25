"""
Coalition Formation Module — CityGrid Traffic Incident Response.
Structured negotiation based on congestion metrics and incident severity.
"""

from typing import Any, Dict, List
from models import CoalitionRequest, CoalitionResponse


class CoalitionManager:
    """Manages coalition formation between agents using data-driven negotiation.

    Accepts coalitions when congestion_ratio > 0.5 or active_incidents >= 2.
    Computes resource allocation based on incident locations and congestion.
    """

    def __init__(self):
        self.active_coalition = False
        self.shared_state: Dict[str, Any] = {}
        self.negotiation_history: List[Dict[str, Any]] = []
        self._coalition_step_count = 0  # Steps where coalition was active
        self._total_steps = 0

    def handle_request(self, request: CoalitionRequest) -> CoalitionResponse:
        """Evaluate a coalition request using congestion metrics."""
        self._total_steps += 1
        partial = request.partial_state

        # Extract metrics from the shared partial state
        global_metrics = partial.get("global_metrics", {})
        congestion_ratio = global_metrics.get("congestion_ratio", 0.0)
        active_incidents_count = global_metrics.get("active_incidents_count", 0)
        total_waiting = global_metrics.get("total_waiting_vehicles", 0)

        # Decision: accept if congestion is high or multiple incidents active
        accepted = congestion_ratio > 0.5 or active_incidents_count >= 2

        # Build negotiation record
        criteria = {
            "congestion_ratio": congestion_ratio,
            "active_incidents_count": active_incidents_count,
            "total_waiting_vehicles": total_waiting,
            "threshold_congestion": 0.5,
            "threshold_incidents": 2,
        }

        if accepted:
            self.active_coalition = True
            self.shared_state.update(partial)

            # Compute resource allocation: prioritize intersections near incidents
            priority_intersections = self._compute_priority_intersections(partial)
            allocation = {
                "priority_intersections": priority_intersections,
                "shared_units": True,
                "congestion_ratio_at_formation": congestion_ratio,
            }

            record = {
                "timestamp": request.timestamp,
                "accepted": True,
                "criteria": criteria,
                "allocation": allocation,
            }
            self.negotiation_history.append(record)

            return CoalitionResponse(
                responder_id="coordinator",
                accepted=True,
                message=(
                    f"Coalition formed. Congestion={congestion_ratio:.2f}, "
                    f"Incidents={active_incidents_count}. "
                    f"Priority intersections: {priority_intersections}"
                ),
                negotiated_resource_allocation=allocation,
            )
        else:
            record = {
                "timestamp": request.timestamp,
                "accepted": False,
                "criteria": criteria,
            }
            self.negotiation_history.append(record)

            return CoalitionResponse(
                responder_id="coordinator",
                accepted=False,
                message=(
                    f"Coalition denied. Congestion={congestion_ratio:.2f} "
                    f"(threshold=0.5), Incidents={active_incidents_count} "
                    f"(threshold=2). Local resources sufficient."
                ),
                negotiated_resource_allocation={},
            )

    def _compute_priority_intersections(
        self, partial: Dict[str, Any]
    ) -> List[List[int]]:
        """Identify priority intersections based on incidents and congestion."""
        priority = []

        # Add incident locations
        for inc in partial.get("active_incidents", []):
            loc = inc.get("location", [])
            if len(loc) >= 2 and loc not in priority:
                priority.append(loc)

        # Add most congested intersections from grid
        congested = []
        for row in partial.get("grid_state", []):
            for cell in row:
                ns_q = cell.get("ns_queue_length", 0)
                ew_q = cell.get("ew_queue_length", 0)
                if ns_q < 0 or ew_q < 0:
                    continue  # Skip masked cells
                total_q = ns_q + ew_q
                if total_q > 10:
                    congested.append(([cell["row"], cell["col"]], total_q))

        # Sort by congestion, take top 4
        congested.sort(key=lambda x: x[1], reverse=True)
        for loc, _ in congested[:4]:
            if loc not in priority:
                priority.append(loc)

        return priority

    def negotiate(
        self, agent_a_state: Dict[str, Any], agent_b_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Compute resource split proportional to each agent's congestion."""
        a_congestion = agent_a_state.get("global_metrics", {}).get(
            "congestion_ratio", 0.0
        )
        b_congestion = agent_b_state.get("global_metrics", {}).get(
            "congestion_ratio", 0.0
        )
        total = a_congestion + b_congestion

        if total == 0:
            split = 0.5
        else:
            split = a_congestion / total

        return {
            "resource_split_a": round(split, 3),
            "resource_split_b": round(1.0 - split, 3),
            "a_congestion": a_congestion,
            "b_congestion": b_congestion,
        }

    def track_step(self) -> None:
        """Call each step to track coalition activity duration."""
        self._total_steps += 1
        if self.active_coalition:
            self._coalition_step_count += 1

    @property
    def coalition_rate(self) -> float:
        """Fraction of steps where coalition was active."""
        if self._total_steps == 0:
            return 0.0
        return self._coalition_step_count / self._total_steps

    def reset(self) -> None:
        """Reset coalition state for a new episode."""
        self.active_coalition = False
        self.shared_state = {}
        self._coalition_step_count = 0
        self._total_steps = 0
