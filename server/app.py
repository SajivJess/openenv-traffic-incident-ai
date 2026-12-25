# Copyright (c) 2026. CityGrid Traffic Incident Response Environment.
# Licensed under BSD-3-Clause.

"""
FastAPI application for the CityGrid Traffic Incident Response Environment.

Exposes the TrafficEnvironment over HTTP endpoints compatible with OpenEnv spec.

Usage:
    uvicorn server.app:app --host 0.0.0.0 --port 8000
"""

import os
import sys

# Add parent directory to path for local execution (python -m server.app)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openenv.core.env_server.http_server import create_app

try:
    from ..models import TrafficAction, TrafficObservation
    from .traffic_environment import TrafficEnvironment
except ImportError:
    from models import TrafficAction, TrafficObservation
    from server.traffic_environment import TrafficEnvironment

# Create the FastAPI app using OpenEnv's create_app helper
# Pass the class (factory) for per-session support
app = create_app(
    TrafficEnvironment,
    TrafficAction,
    TrafficObservation,
    env_name="citygrid_traffic_env",
)


def main():
    """Entry point for direct execution."""
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
