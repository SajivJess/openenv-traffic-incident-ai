"""
CityGrid Traffic Incident Response Environment — Client.

Provides the TrafficEnv client for connecting to the environment server.
"""

from openenv.core.env_client import EnvClient

try:
    from .models import TrafficAction, TrafficObservation
except ImportError:
    from models import TrafficAction, TrafficObservation


class TrafficEnv(EnvClient):
    """
    Client for the CityGrid Traffic Incident Response Environment.

    Connects to a running server and provides reset/step/state methods.

    Example:
        >>> with TrafficEnv(base_url="http://localhost:8000").sync() as env:
        ...     result = env.reset(task_name="violation_detection", seed=42)
        ...     result = env.step(TrafficAction(
        ...         action_type="flag_violation",
        ...         parameters={"violation_id": "VIO-001"}
        ...     ))
        ...     print(result.observation)
    """

    pass  # EnvClient provides all needed functionality
