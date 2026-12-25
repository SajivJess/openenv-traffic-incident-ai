---
title: CityGrid Traffic Incident Response Environment
emoji: 🚦
colorFrom: green
colorTo: blue
sdk: docker
pinned: false
---

# CityGrid Traffic Incident Response Environment

<div align="center">

[![OpenEnv](https://img.shields.io/badge/OpenEnv-compatible-green?style=for-the-badge)](https://github.com/SajivJess/openenv-traffic-incident-ai)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-OpenEnv%20Server-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-HF%20Spaces-2496ED?style=for-the-badge&logo=docker&logoColor=white)](Dockerfile)
[![License](https://img.shields.io/badge/License-BSD--3--Clause-lightgrey?style=for-the-badge)](LICENSE)

**An OpenEnv-compliant 4×4 urban traffic operations center simulation with a deterministic physics engine, FastAPI HTTP/WebSocket server, Python client, Docker runtime, and reproducible LLM agent benchmarking.**

</div>

---

## Table of Contents

- [Purpose & What Problem Does It Solve?](#purpose--what-problem-does-it-solve)
- [Innovation & Key Highlights](#innovation--key-highlights)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Prerequisites & Step-by-Step Installation](#prerequisites--step-by-step-installation)
- [Step-by-Step How to Use](#step-by-step-how-to-use)
- [Environment Variables](#environment-variables)
- [Baseline Evaluation](#baseline-evaluation)
- [Project Structure](#project-structure)
- [Contributing & License](#contributing--license)

---

## Purpose & What Problem Does It Solve?

Evaluating autonomous AI agents on urban traffic control and emergency dispatch is difficult because real traffic management systems are closed, non-reproducible, or lack standardized environment interfaces. Static toy grids also omit real operational hazards such as sensor outages, signal phase cooldowns, traffic spillback, and escalating multi-intersection incidents.

**CityGrid Traffic Incident Response Environment** (`citygrid-traffic-env`) provides an open, deterministic, OpenEnv-compatible testbed on a 4×4 intersection grid where AI agents and reinforcement learning policies can:
- Manage signal phases (`NS_GREEN`, `EW_GREEN`, `ALL_RED`) and green-phase durations while avoiding unsafe `ALL_GREEN` collisions.
- Dispatch emergency units (`ambulance`, `tow_truck`, `fire_truck`) and coordinate traffic rerouting around blocked intersections before incidents escalate.
- Detect and flag expiring traffic violations (`red_light`, `speeding`, `wrong_way`, `illegal_turn`) under realistic loop-detector degradation (40% offline sensors reporting `-1`).
- Benchmark models reproducibly across seeded episodes via HTTP APIs, a Python `EnvClient` (`TrafficEnv`), or an OpenAI-compatible inference runner (`inference.py`).

> **Looking for the Multi-Agent & Interactive Dashboard?** The [`multi-agent-dashboard`](https://github.com/SajivJess/openenv-traffic-incident-ai/tree/multi-agent-dashboard) branch extends this environment with a 3-agent Groq orchestration loop (`ScenarioArchitect`, `ResponseCoordinator`, `OversightJudge`), coalition formation, RLAIF/GRPO fine-tuning (`train_grpo.py`), and a live Streamlit Operations HUD (`dashboard.py`).

---

## Innovation & Key Highlights

- **Deterministic Grid Under Partial Sensor Uncertainty (`server/simulation.py`)**: All arrivals, spillback, and scheduled events flow through a seeded `random.Random(seed)` generator. Offline loop detectors report `-1` queue lengths when `sensor_online=false`, forcing agents to infer congestion from neighboring intersections.
- **Safety-Aware Reward & Collision Guard**: Combines continuous step rewards (`0.35 × throughput + 0.25 × wait_score + 0.20 × dispatch_ratio + 0.10 × reroute_score + 0.10 × safety`) with an immediate `-1.0` collision override if `ALL_GREEN` is ever triggered.
- **Safety-Constrained LLM Action Filter (`inference.py`)**: Validates and repairs raw LLM JSON responses (`safety_filter`), blocks `ALL_GREEN` commands, clamps green durations to `[15, 60]`, prioritizes active incidents, and exports reproducible JSON + CSV leaderboards.
- **Strict Open-Interval Task Scoring (`server/tasks.py`)**: Clamps final task scores via `clamp_open_unit_interval` (`(0, 1)`) for automated OpenEnv validator compatibility.
- **Containerized HF Spaces Runtime (`Dockerfile`)**: Exposes `uvicorn server.app:app` on `${PORT:-7860}` with an active `/health` check.

---

## Features

### Action & Observation Space (`models.py`)
- **7 Action Types (`TrafficAction`)**:
  - `change_signal` — Set `parameters.phase` (`NS_GREEN`, `EW_GREEN`, `ALL_RED`) at `[row, col]` (respecting 3-tick cooldown)
  - `adjust_timing` — Set `parameters.duration` (`10–60` ticks) at `[row, col]`
  - `dispatch_emergency` — Send `ambulance`, `tow_truck`, or `fire_truck` (`parameters.unit_type`) to `[row, col]`
  - `reroute_traffic` — Divert `north`, `south`, `east`, or `west` (`parameters.direction`) at `[row, col]`
  - `flag_violation` — Flag a pending violation using `parameters.violation_id` before `expires_at`
  - `clear_incident` — Mark an incident resolved once the dispatched unit arrives (`eta <= 0`)
  - `noop` — Advance one simulation tick with no intervention
- **Structured Observations (`TrafficObservation`)**: `time_step`, `task_name`, 4×4 `grid_state`, `active_incidents`, `pending_violations`, `emergency_vehicles`, `active_reroutes`, `global_metrics`, `reward`, `done`, and `message`.

### Benchmark Tasks (`server/tasks.py`)
| Task | Max Steps | Difficulty | Objective |
| :--- | :---: | :--- | :--- |
| `violation_detection` | 20 | Easy | Detect and flag 5 expiring traffic violations |
| `traffic_management` | 40 | Medium | Maintain flow during a 2× rush-hour surge (step 5) & 2 incidents |
| `multi_incident_response` | 60 | Hard | Handle cascading accidents, 40% sensor outage, and simultaneous violations |

### OpenEnv HTTP Endpoints (`server/app.py`)
- `GET /health` — Server health check (`{"status": "healthy"}`)
- `POST /reset` — Start a seeded episode (`{"seed": 42, "task_name": "violation_detection"}`)
- `POST /step` — Submit a `TrafficAction` and receive `TrafficObservation`
- `GET /state` — Inspect current `TrafficState` (`episode_id`, `step_count`, `task_name`, `max_steps`, `score`)

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Environment Runtime** | Python 3.10+, `openenv-core[core]>=0.2.2`, Pydantic `>=2.0` | OpenEnv `Environment` & `EnvClient` interfaces, typed schemas |
| **API Server** | FastAPI (`>=0.115.0`), Uvicorn (`>=0.24.0`) | HTTP + WebSocket OpenEnv server (`server/app.py`) |
| **LLM Inference Client** | `openai>=1.0.0`, `requests>=2.31.0` | Hugging Face Router / OpenAI-compatible multi-seed evaluation (`inference.py`) |
| **Packaging & Container** | `pyproject.toml`, `uv.lock`, `Dockerfile` (`python:3.11-slim`) | Editable/wheel packaging and Docker / HF Spaces deployment |
| **Testing** | `pytest>=8.0.0`, `test_env.py`, `test_determinism.py` | Episode smoke tests & deterministic seed checks |

---

## Prerequisites & Step-by-Step Installation

### Prerequisites
- **Python 3.10+** (Python 3.11 or 3.12 recommended) and `pip`
- **Git**
- *(Optional)* **Docker** for containerized execution
- *(Optional, only for `inference.py`)* An API key from Hugging Face (`HF_TOKEN`) or an OpenAI-compatible provider (`OPENAI_API_KEY`)

### Step 1: Clone the Repository
```bash
git clone https://github.com/SajivJess/openenv-traffic-incident-ai.git
cd openenv-traffic-incident-ai
```
*(To use the multi-agent Groq system and Streamlit dashboard, switch to `git checkout multi-agent-dashboard`.)*

### Step 2: Create & Activate a Virtual Environment
```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# Windows CMD
.venv\Scripts\activate.bat
# macOS / Linux
source .venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -e ".[dev]"
```
*(Or install server-only runtime dependencies with `pip install -r server/requirements.txt`.)*

### Step 4: Configure Environment Variables (for `inference.py`)
```bash
cp .env.example .env
# Windows PowerShell: Copy-Item .env.example .env
```
Open `.env` (or export variables in your shell) and add your `HF_TOKEN` or `OPENAI_API_KEY`.

---

## Step-by-Step How to Use

### 1. Run Verification Tests (No API Key Required)
```bash
python test_env.py
python test_determinism.py
pytest -q
```

### 2. Start the OpenEnv HTTP Server
```bash
python -m server.app
```
The server starts on `http://localhost:8000` (or the `PORT` environment variable). Verify it is running:
```bash
curl http://localhost:8000/health
```

### 3. Interact via HTTP (`reset` → `step` → `state`)
```bash
curl -X POST http://localhost:8000/reset \
  -H "Content-Type: application/json" \
  -d '{"seed": 42, "task_name": "traffic_management"}'

curl -X POST http://localhost:8000/step \
  -H "Content-Type: application/json" \
  -d '{"action": {"action_type": "change_signal", "target_intersection": [1, 2], "parameters": {"phase": "EW_GREEN"}}}'

curl http://localhost:8000/state
```

### 4. Interact via the Python Client (`TrafficEnv`)
With `python -m server.app` running:
```python
from citygrid_traffic_env import TrafficAction, TrafficEnv

with TrafficEnv(base_url="http://localhost:8000").sync() as env:
    obs = env.reset(task_name="violation_detection", seed=42)
    step_res = env.step(
        TrafficAction(
            action_type="change_signal",
            target_intersection=[1, 2],
            parameters={"phase": "EW_GREEN"},
        )
    )
    print(step_res.observation.global_metrics)
```

### 5. Run LLM Baseline & Multi-Seed Evaluation (`inference.py`)
Set `HF_TOKEN` or `OPENAI_API_KEY` (plus `API_BASE_URL` and `MODEL_NAME`), then run:
```bash
# Single run across all 3 benchmark tasks
python inference.py

# Multi-seed robustness evaluation (exports JSON + CSV leaderboard)
python inference.py --multi-seed --seeds 42,7,21,100,123 --output-file multi_seed_results.json --leaderboard-file leaderboard.csv
```

### 6. Run with Docker
```bash
docker build -t citygrid-traffic-env .
docker run -p 7860:7860 citygrid-traffic-env
```
The containerized API is then available at `http://localhost:7860/health`.

---

## Environment Variables

Configure these via shell exports or a local `.env` file (see [`.env.example`](.env.example)):

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `API_BASE_URL` | Optional | `https://router.huggingface.co/v1` | OpenAI-compatible LLM inference base URL |
| `MODEL_NAME` | Optional | `Qwen/Qwen2.5-72B-Instruct` | Model identifier used by `inference.py` |
| `HF_TOKEN` | Yes (or `OPENAI_API_KEY`) | — | Hugging Face inference token (only for `inference.py`) |
| `OPENAI_API_KEY` | Alternative to `HF_TOKEN` | — | OpenAI or OpenRouter API key (only for `inference.py`) |
| `PORT` | Optional | `8000` (`7860` in Docker) | Bind port for `uvicorn` / `server.app` |

---

## Baseline Evaluation

Recorded from a 2-seed evaluation run (`42, 7`) using `openai/gpt-4o-mini` reported in repository baseline logs:

| Task | Score | Model |
| :--- | :---: | :--- |
| `violation_detection` (easy) | `1.00` | `openai/gpt-4o-mini` |
| `traffic_management` (medium) | `0.8625` | `openai/gpt-4o-mini` |
| `multi_incident_response` (hard) | `0.7706` | `openai/gpt-4o-mini` |
| **Average** | **`0.8777`** | |

---

## Project Structure

```text
openenv-traffic-incident-ai/
├── .env.example               # Template environment variables for inference & server port
├── .gitignore                 # Excludes .env*, .venv/, caches, evaluation logs & binaries
├── CONTRIBUTING.md            # Contributor setup & verification guide
├── Dockerfile                 # python:3.11-slim container with /health check (port 7860)
├── LICENSE                    # BSD 3-Clause License
├── openenv.yaml               # OpenEnv manifest (fastapi, server.app:app)
├── pyproject.toml             # Package configuration & dependencies
├── uv.lock                    # Locked dependency tree
├── README.md                  # Space card & documentation
├── __init__.py                # Package exports (TrafficAction, TrafficObservation, TrafficState, TrafficEnv)
├── models.py                  # Pydantic schemas & enums
├── client.py                  # TrafficEnv(EnvClient) wrapper
├── inference.py               # Single-seed & multi-seed LLM evaluation CLI
├── test_env.py                # Episode smoke tests for all 3 tasks
├── test_determinism.py        # Seeded reproducibility verification
└── server/
    ├── __init__.py
    ├── app.py                 # FastAPI OpenEnv server entry point
    ├── simulation.py          # Deterministic 4×4 traffic simulation engine
    ├── tasks.py               # Task definitions & (0, 1)-clamped graders
    ├── traffic_environment.py # OpenEnv TrafficEnvironment implementation
    └── requirements.txt       # Minimal Docker server dependencies
```

---

## Contributing & License

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

This project is licensed under the **BSD 3-Clause License** — see [LICENSE](LICENSE) for details.
