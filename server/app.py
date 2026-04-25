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

# Add parent directory to path for models import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from openenv.core.env_server.http_server import create_app
except ImportError:
    from openenv.core.env_server.http_server import create_app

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

# Add CORS middleware for frontend dev server
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def main():
    """Entry point for direct execution."""
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
