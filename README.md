---
title: CityGrid Traffic Incident Response Environment
emoji: 🚦
colorFrom: green
colorTo: blue
sdk: docker
pinned: false
---

# CityGrid Traffic Incident Response Environment (HF Spaces Build)

<div align="center">

![OpenEnv](https://img.shields.io/badge/OpenEnv-compatible-green?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Port%207860-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-HF%20Spaces-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-BSD--3--Clause-lightgrey?style=for-the-badge)

**OpenEnv-compliant 4×4 traffic operations center simulation with FastAPI HTTP/WebSocket server, Docker HF Spaces runtime, and RL-inspired adaptive LLM baseline evaluation.**

</div>

---

## Table of Contents

- [Project Description](#-project-description)
- [Innovation & Key Highlights](#-innovation--key-highlights)
- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Environment Variables](#-environment-variables)
- [Baseline Evaluation](#-baseline-evaluation)

---

## Project Description

**CityGrid Traffic Incident Response Environment** (`citygrid_traffic_env`) is the production Docker/Hugging Face Spaces deployment branch of the 4×4 traffic operations simulation (`main` branch of `SajivJess/openenv-traffic-incident-ai`).

AI agents interact with `TrafficEnvironment` (`server/traffic_environment.py`) via OpenEnv's FastAPI `create_app` server (`server/app.py`) or direct Python execution (`inference.py`) to coordinate signal phases, adjust green durations, dispatch emergency vehicles, reroute traffic, and flag expiring violations across three progressive tasks (`violation_detection`, `traffic_management`, `multi_incident_response`).

---

## Innovation & Key Highlights

- **Deterministic Grid Under Realistic Uncertainty (`server/simulation.py`)**: Models loop-detector counts, `40%` sensor outages (queue values reported as `-1` when `sensor_online=false`), 3-tick signal cooldowns, queue inertia, and escalating unhandled incidents.
- **Safety-Aware Reward & Collision Guard**: Combines continuous step rewards (`0.35 × throughput_ratio + 0.25 × wait_time_score + 0.20 × dispatch_score + 0.10 × reroute_effectiveness + 0.10 × safety_bonus`) with a hard `-1.0` collision override for unsafe `ALL_GREEN` actions.
- **Adaptive RL-Inspired Inference & Safety Filter (`inference.py`)**: Pairs OpenAI-compatible LLM inference (Hugging Face Router or OpenRouter) with state-binned reward-weighted adaptation, safety-constrained action validation, and `clamp_open_unit_interval` (`(0, 1)` open-interval clamping for strict validator compliance).
- **Reproducible Multi-Seed Benchmarking & CSV Leaderboard**: Supports `--multi-seed` statistical evaluation (mean, std, min, max) and exports structured run logs to `multi_seed_results.json` and `leaderboard.csv`.
- **Containerized HF Spaces Health-Checked Runtime (`Dockerfile`)**: Runs `uvicorn server.app:app` on `${PORT:-7860}` with an active `/health` check.

---

## Features

### Action & Observation Space (`models.py`)
- **7 Action Types**: `change_signal` (`NS_GREEN` | `EW_GREEN` | `ALL_RED`), `adjust_timing` (`10–60` ticks), `dispatch_emergency` (`ambulance` | `tow_truck` | `fire_truck`), `reroute_traffic` (`north` | `south` | `east` | `west`), `flag_violation`, `clear_incident`, and `noop`.
- **Rich Structured Observations**: `time_step`, `task_name`, 4×4 `grid_state`, `active_incidents`, `pending_violations`, `emergency_vehicles`, `active_reroutes`, `global_metrics`, and human-readable `message`.

### Benchmark Tasks (`server/tasks.py`)
| Task | Max Steps | Difficulty | Objective |
| :--- | :---: | :--- | :--- |
| `violation_detection` | 20 | Easy | Detect and flag 5 expiring traffic violations |
| `traffic_management` | 40 | Medium | Optimize rush-hour flow (traffic doubles at step 5) & 2 incidents |
| `multi_incident_response` | 60 | Hard | Handle cascading accidents, 40% sensor outage, and simultaneous violations |

### OpenEnv HTTP Endpoints (`server/app.py`)
- `POST /reset` — Start a seeded episode (`{"seed": 42, "task_name": "violation_detection"}`)
- `POST /step` — Execute a `TrafficAction`
- `GET /state` — Inspect current episode state
- `GET /health` — Container health check endpoint

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Environment Runtime** | Python 3.10+ / 3.11, `openenv-core>=0.2.2`, Pydantic `>=2.0` | OpenEnv `Environment` interface, typed `TrafficAction` / `TrafficObservation` |
| **API Server** | FastAPI (`>=0.115.0`), Uvicorn (`>=0.24.0`) | HTTP + WebSocket OpenEnv server (`server/app.py`) |
| **LLM Inference Client** | `openai>=1.0.0`, `requests>=2.31.0` | Hugging Face Router / OpenRouter inference & multi-seed evaluation (`inference.py`) |
| **Packaging & Container** | `pyproject.toml`, `uv.lock`, `Dockerfile` (`python:3.11-slim`) | Dependency locking and Hugging Face Spaces Docker deployment (port `7860`) |
| **Testing** | `pytest>=8.0.0`, `pytest-cov>=4.0.0` | Optional `[dev]` test tooling |

---

## Project Structure

```text
openenv_hf/
├── .gitignore                 # Ignores .env*, .venv/, caches, evaluation JSON/CSV outputs
├── Dockerfile                 # python:3.11-slim container with healthcheck on port 7860
├── openenv.yaml               # OpenEnv manifest (fastapi, server.app:app)
├── pyproject.toml             # Package metadata & dependencies
├── uv.lock                    # Locked dependency tree
├── README.md                  # HF Space card & documentation
├── __init__.py                # Package exports
├── models.py                  # TrafficAction & TrafficObservation schemas
├── client.py                  # TrafficEnv(EnvClient) wrapper
├── inference.py               # Multi-seed LLM inference & leaderboard exporter
└── server/
    ├── __init__.py
    ├── app.py                 # FastAPI entry point
    ├── simulation.py          # Deterministic 4×4 traffic simulation engine
    ├── tasks.py               # Task definitions & graders
    ├── traffic_environment.py # OpenEnv TrafficEnvironment implementation
    └── requirements.txt       # Docker server dependencies
```

---

## Getting Started

### Prerequisites
- Python **3.10+**
- Docker (optional, for containerized deployment)

### Local Setup & Server Run
```bash
git clone https://github.com/SajivJess/openenv-traffic-incident-ai.git
cd openenv-traffic-incident-ai

python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -e .
python -m server.app
```
The server listens on `http://localhost:8000` locally (or `PORT` if set).

### Multi-Seed Inference Evaluation
```bash
python inference.py --multi-seed --seeds 42,7,21,100,123 --output-file multi_seed_results.json --leaderboard-file leaderboard.csv
```

### Docker Run
```bash
docker build -t citygrid-traffic-env .
docker run -p 7860:7860 citygrid-traffic-env
```

---

## Environment Variables

Configure these environment variables before running `inference.py` or containerized deployments (never commit real tokens):

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `API_BASE_URL` | Optional | `https://router.huggingface.co/v1` | OpenAI-compatible LLM inference base URL |
| `MODEL_NAME` | Optional | `Qwen/Qwen2.5-72B-Instruct` | Model ID for `inference.py` |
| `HF_TOKEN` | Yes (or `OPENAI_API_KEY`) | — | Hugging Face token (never commit) |
| `OPENAI_API_KEY` | Alternative to `HF_TOKEN` | — | OpenAI or OpenRouter API key |
| `PORT` | Optional | `8000` (`7860` in Docker) | HTTP port for `uvicorn` / `server.app` |

---

## Baseline Evaluation

Recorded from the 2-seed evaluation run (`42,7`) using `openai/gpt-4o-mini` reported in the repository baseline logs:

| Task | Score | Model |
| :--- | :---: | :--- |
| `violation_detection` (easy) | `1.00` | `openai/gpt-4o-mini` |
| `traffic_management` (medium) | `0.8625` | `openai/gpt-4o-mini` |
| `multi_incident_response` (hard) | `0.7706` | `openai/gpt-4o-mini` |
| **Average** | **`0.8777`** | |

---

## License

BSD 3-Clause License
