"""
CityGrid Traffic Incident Response Environment.

A real-world traffic management simulation for training and evaluating
AI agents using the OpenEnv standard API.

Tasks:
  - violation_detection (easy): Spot and flag traffic violations
  - traffic_management (medium): Optimize signals during rush hour
  - multi_incident_response (hard): Handle cascading crises

Example:
    >>> from citygrid_traffic_env import TrafficAction, TrafficObservation, TrafficEnv
    >>>
    >>> with TrafficEnv(base_url="http://localhost:8000").sync() as env:
    ...     result = env.reset()
    ...     result = env.step(TrafficAction(
    ...         action_type="change_signal",
    ...         target_intersection=[1, 2],
    ...         parameters={"phase": "EW_GREEN"}
    ...     ))
"""

try:
    from .models import TrafficAction, TrafficObservation, TrafficState
    from .client import TrafficEnv
except ImportError:
    from models import TrafficAction, TrafficObservation, TrafficState
    from client import TrafficEnv

__all__ = [
    "TrafficAction",
    "TrafficObservation",
    "TrafficState",
    "TrafficEnv",
]
