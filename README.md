# 🚦 CityGrid Traffic Incident Response Environment

> An OpenEnv-compliant simulation where AI agents learn to manage a city's traffic operations center — handling signal timing, emergency dispatch, incident response, and traffic violations across a 4×4 intersection grid.

[![OpenEnv](https://img.shields.io/badge/OpenEnv-compatible-green)](https://github.com/meta-pytorch/OpenEnv)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://python.org)
[![License](https://img.shields.io/badge/License-BSD--3--Clause-lightgrey)](LICENSE)

---

## 🎯 Motivation

Traffic management is one of the most impactful real-world decision-making problems:

- **400,000+ accidents** annually in the US alone involve intersection-related factors
- Traffic controllers at city operations centers make **split-second decisions** about signal timing, emergency response, and incident management
- Current systems are mostly rule-based — there's a **real gap** for RL/agent-based optimization

This environment models the core challenges of a Traffic Operations Center (TOC), providing a rich training ground for AI agents that must balance safety, emergency response, and traffic flow optimization under uncertainty.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Agent (LLM)                       │
│         Reads observations, sends actions            │
└──────────────┬──────────────────────┬───────────────┘
               │ step(action)         │ reset()
               ▼                      ▼
┌─────────────────────────────────────────────────────┐
│              TrafficEnvironment                      │
│   ┌─────────────────┐  ┌──────────────────┐         │
│   │  Simulation      │  │  Task + Grader   │         │
│   │  Engine          │  │  (3 difficulty   │         │
│   │  (4×4 grid,      │  │   levels)        │         │
│   │   vehicles,      │  └──────────────────┘         │
│   │   signals,       │                               │
│   │   incidents)     │                               │
│   └─────────────────┘                                │
│              ▲                                       │
│              │ FastAPI (WebSocket + HTTP)             │
└──────────────┼───────────────────────────────────────┘
               │
    ┌──────────┴──────────┐
    │   Docker Container   │
    │   (HF Space)         │
    └─────────────────────┘
```

---

## 🎮 Action Space

The agent can perform **6 action types** (plus noop):

| Action | Description | Parameters |
|--------|-------------|------------|
| `change_signal` | Set intersection signal phase | `phase`: NS_GREEN \| EW_GREEN \| ALL_RED |
| `adjust_timing` | Change green phase duration | `duration`: 10–60 ticks |
| `dispatch_emergency` | Send emergency unit to incident | `unit_type`: ambulance \| tow_truck \| fire_truck |
| `reroute_traffic` | Block/divert traffic direction | `direction`: north \| south \| east \| west |
| `flag_violation` | Flag a detected violation | `violation_id`: string |
| `clear_incident` | Mark resolved incident for cleanup | — |
| `noop` | Do nothing this tick | — |

### Action JSON Format
```json
{
    "action_type": "dispatch_emergency",
    "target_intersection": [2, 1],
    "parameters": {"unit_type": "ambulance"}
}
```

---

## 👁️ Observation Space

Each observation contains:

| Field | Type | Description |
|-------|------|-------------|
| `time_step` | int | Current simulation tick |
| `task_name` | string | Active task identifier |
| `grid_state` | 4×4 array | Intersection states (signals, queues, sensor status) |
| `active_incidents` | list | Unresolved accidents/breakdowns |
| `pending_violations` | list | Violations to flag (with expiry) |
| `emergency_vehicles` | list | Dispatched units with ETA |
| `active_reroutes` | list | Traffic diversions in effect |
| `global_metrics` | dict | Throughput, wait times, congestion, collisions |
| `message` | string | Human-readable status |

### Realistic Constraints
- **Loop detector data**: Queue lengths are integer counts (not GPS)
- **Sensor failures**: Some detectors may go offline (queue = -1)
- **Signal cooldowns**: 3-tick minimum between signal changes
- **Queue inertia**: Congestion takes time to clear
- **Incident escalation**: Unhandled accidents worsen every 5 ticks

---

## 📋 Tasks

### Task 1: Violation Detection (Easy)
| Property | Value |
|----------|-------|
| Max Steps | 20 |
| Difficulty | ⭐ Easy |
| Objective | Detect and flag 5 traffic violations |
| Score Formula | `flagged/total - 0.1 × false_flags` |

5 violations appear at predetermined ticks. The agent must read `pending_violations` and use `flag_violation` with the correct ID before expiry.

### Task 2: Traffic Management (Medium)
| Property | Value |
|----------|-------|
| Max Steps | 40 |
| Difficulty | ⭐⭐ Medium |
| Objective | Optimize flow during rush hour with 2 incidents |
| Score Formula | `0.4×throughput + 0.3×wait_time + 0.2×incidents + 0.1×congestion` |

Traffic doubles at step 5. Two incidents occur at steps 10 and 20. Agent must balance signal optimization with emergency response.

### Task 3: Multi-Incident Response (Hard)
| Property | Value |
|----------|-------|
| Max Steps | 60 |
| Difficulty | ⭐⭐⭐ Hard |
| Objective | Manage cascading crises with sensor failures |
| Score Formula | `0.25×incidents + 0.25×response_time + 0.20×throughput + 0.20×safety + 0.10×violations` |

Crisis timeline:
- **Step 1**: Major accident at central intersection
- **Step 5**: 40% of sensors go offline
- **Step 15**: Secondary accident
- **Step 20**: 3 simultaneous violations
- **Step 30**: Situation escalates if unresolved

---

## 🏆 Reward Function

The reward function provides **continuous signal** at every step (not just end-of-episode):

```
reward = 0.35 × throughput_ratio      # How many vehicles are clearing?
       + 0.25 × wait_time_score       # How short are queue waits?
       + 0.20 × dispatch_score        # Are incidents being handled?
       + 0.10 × reroute_effectiveness # Are reroutes helping?
       + 0.10 × safety_bonus          # No collisions?

# OVERRIDE: Setting ALL_GREEN → collision → reward = -1.0
```

---

## 🚀 Setup & Usage

### Prerequisites
- Python 3.10+
- pip

### Local Installation
```bash
# Clone the repository
git clone <repo-url>
cd citygrid-traffic-env

# Install dependencies
pip install -e .

# Run the server locally
python -m server.app
# Server starts at http://localhost:8000
```

### Running the Inference Script
```bash
# Set environment variables
export API_BASE_URL="https://router.huggingface.co/v1"
export MODEL_NAME="Qwen/Qwen2.5-72B-Instruct"
export HF_TOKEN="your-token-here"

# Run inference
python inference.py
```

### Docker
```bash
docker build -t citygrid-traffic-env .
docker run -p 8000:8000 citygrid-traffic-env
```

---

## 📊 Baseline Scores

| Task | Score | Model |
|------|-------|-------|
| violation_detection (easy) | ~0.40 | Qwen2.5-72B-Instruct |
| traffic_management (medium) | ~0.35 | Qwen2.5-72B-Instruct |
| multi_incident_response (hard) | ~0.20 | Qwen2.5-72B-Instruct |
| **Average** | **~0.32** | |

*Scores are baseline — a well-tuned agent should significantly outperform these.*

---

## 📁 Project Structure

```
citygrid-traffic-env/
├── openenv.yaml              # OpenEnv manifest
├── pyproject.toml             # Dependencies
├── models.py                  # Pydantic Action/Observation models
├── client.py                  # TrafficEnv(EnvClient) wrapper
├── __init__.py                # Package exports
├── inference.py               # Baseline inference script
├── README.md                  # This file
├── Dockerfile                 # Container for HF Spaces
├── .dockerignore              # Docker exclusions
└── server/
    ├── __init__.py
    ├── app.py                 # FastAPI entry point
    ├── simulation.py          # Traffic simulation engine
    ├── tasks.py               # Task definitions & graders
    ├── traffic_environment.py # OpenEnv Environment implementation
    └── requirements.txt       # Docker dependencies
```

---

## 🔧 API Reference

### `POST /reset`
Reset the environment for a new episode.
```json
{"seed": 42, "task_name": "violation_detection"}
```

### `POST /step`
Execute an action.
```json
{
    "action": {
        "action_type": "change_signal",
        "target_intersection": [1, 2],
        "parameters": {"phase": "EW_GREEN"}
    }
}
```

### `GET /state`
Get current environment state (episode_id, step_count, score).

### `GET /health`
Health check endpoint.

---

## 📜 License

BSD 3-Clause License
