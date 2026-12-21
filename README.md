---
title: CityGrid Traffic Incident Response Environment
emoji: 🚦
colorFrom: green
colorTo: blue
sdk: docker
pinned: false
---

# CityGrid Traffic Incident Response — Multi-Agent OpenEnv & Dashboard

<div align="center">

![OpenEnv](https://img.shields.io/badge/OpenEnv-0.2.2%2B-green?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-OpenEnv%20Server-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-HUD%20Dashboard-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![License](https://img.shields.io/badge/License-BSD--3--Clause-lightgrey?style=for-the-badge)

**OpenEnv-compliant 4×4 city traffic operations simulation featuring a three-agent Groq LLM orchestra, coalition negotiation, RLAIF negative-buffer learning, GRPO fine-tuning, and a live Streamlit Operations HUD.**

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

---

## Project Description

**CityGrid Traffic Incident Response** models the real-time operational loop of a Traffic Operations Center across a deterministic **4×4 intersection grid** (`16` named junctions from *Park Gate* to *Airport Link*):

1. **OpenEnv FastAPI Simulation Backend (`server/`)** — Deterministic grid engine (`simulation.py`), three progressive benchmark tasks (`violation_detection`, `traffic_management`, `multi_incident_response`), partial observability (`-1` when loop detectors go offline), signal cooldowns, and collision checks.
2. **Multi-Agent Orchestration & RLAIF (`agents.py`, `inference.py`, `coalition.py`, `learning_loop.py`)** — Three Groq-hosted LLMs collaborate under partial observability:
   - **Scenario Architect** (`llama-3.3-70b-versatile`)
   - **Response Coordinator** (`llama-3.1-8b-instant`)
   - **Oversight Judge** (`llama-3.3-70b-versatile`)
3. **Interactive Operations Dashboard (`dashboard.py`)** — Live Streamlit + Plotly cyber-operations HUD showing real-time junction states, active incidents, dispatched emergency units, and coordinator/judge telemetry with manual scenario triggers.

---

## Innovation & Key Highlights

- **Partial Observability & Coalition Negotiation (`coalition.py`)**: The coordinator operates on partial state (`get_partial_state`) and triggers metric-driven coalition formation (`congestion_ratio > 0.5` or `active_incidents >= 2`) to allocate shared priority intersections.
- **Four Independent Reward Functions (`rewards.py`)**: Combines `reward_incident_resolution`, `reward_traffic_flow`, `reward_coalition_success`, and `reward_oversight_accuracy`, alongside environment collision penalties (`ALL_GREEN` → `-1.0`).
- **RLAIF Negative Buffer & GRPO Training (`learning_loop.py`, `train_grpo.py`)**: Logs `(state, bad_action, correct_action, reason)` tuples from the Oversight Judge into `NegativeBuffer` and formats prompt-completion pairs (`grpo_training_data.json`) for Unsloth + TRL GRPO fine-tuning.
- **Thread-Safe Groq Key Rotation (`api_keys.py`)**: `GroqKeyRotator` supports comma-separated `GROQ_API_KEYS`, tracks per-key `429` cooldowns, and balances concurrent requests across available keys.
- **Dual Interface (`dashboard.py` + `server/app.py`)**: Run the interactive Streamlit HUD directly or expose standard OpenEnv HTTP endpoints (`GET /health`, `POST /reset`, `POST /step`, `GET /state`).

---

## Features

### Environment & Action Space (`models.py`, `server/tasks.py`)
- **6 Control Actions + `noop`**: `change_signal` (`NS_GREEN`, `EW_GREEN`, `ALL_RED`), `adjust_timing` (`10–60` ticks), `dispatch_emergency` (`ambulance`, `tow_truck`, `fire_truck`), `reroute_traffic` (`north`, `south`, `east`, `west`), `flag_violation`, `clear_incident`.
- **Three Benchmark Tasks**:
  - `violation_detection` (20 steps, Easy): Detect and flag 5 expiring traffic violations.
  - `traffic_management` (40 steps, Medium): Balance rush-hour surge and 2 incidents.
  - `multi_incident_response` (60 steps, Hard): Handle cascading accidents with 40% sensor outages and simultaneous violations.

### Live Streamlit HUD (`dashboard.py`)
- Renders all 16 named intersections with pulse alerts for critical incidents and rescue tracking.
- Runs `ResponseCoordinator` and `OversightJudge` live against `TrafficEnvironment`.
- Supports scenario switching (*Calm City*, *Rush Hour*, *Emergency Chaos*) and live Plotly telemetry charts.

### Multi-Seed Evaluation (`inference.py`)
- Executes multi-round, multi-seed rollouts (`--rounds`, `--seeds`, `--buffer-capacity`, `--output-file`) with adaptive difficulty (`difficulty.py`) and curve plotting (`metrics.py`).

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Environment Spec** | `openenv-core>=0.2.2`, FastAPI, Uvicorn, Pydantic | OpenEnv HTTP server (`server/app.py`), `TrafficAction`/`TrafficObservation` schemas |
| **LLM Inference** | Groq OpenAI-compatible API (`openai>=1.0.0`), `python-dotenv` | Multi-agent prompting & automatic key rotation (`api_keys.py`) |
| **Dashboard UI** | Streamlit (`>=1.30.0`), Plotly (`>=5.18.0`) | Live interactive city grid operations HUD (`dashboard.py`) |
| **RL Fine-Tuning** | Unsloth, TRL, PyTorch, Datasets (`[training]` optional) | GRPO training over RLAIF negative-buffer examples (`train_grpo.py`) |
| **Verification** | `pytest`, `test_env.py`, `test_determinism.py` | Environment smoke tests & deterministic seed verification |

---

## Project Structure

```text
openenv/
├── .env.example               # Template for Groq API keys & model IDs
├── .gitignore                 # Excludes .env*, .venv/, frontend/, logs, generated outputs
├── Dockerfile                 # Container image for OpenEnv server
├── openenv.yaml               # OpenEnv manifest
├── pyproject.toml             # Package configuration & dependencies
├── README.md                  # Project documentation
├── start.bat / stop.bat       # Windows launch & teardown scripts (FastAPI + Streamlit)
├── __init__.py                # Package exports
├── models.py                  # Pydantic TrafficAction, TrafficObservation, Coalition schemas
├── client.py                  # TrafficEnv(EnvClient) wrapper
├── agents.py                  # ScenarioArchitect, ResponseCoordinator, OversightJudge
├── api_keys.py                # Thread-safe GroqKeyRotator
├── coalition.py               # CoalitionManager negotiation & allocation
├── difficulty.py              # Adaptive difficulty controller
├── rewards.py                 # 4-component multi-agent reward functions
├── learning_loop.py           # NegativeBuffer & GRPO training data formatter
├── metrics.py                 # Multi-seed score tracking & curve plotting
├── train_grpo.py              # Unsloth + TRL GRPO training script
├── inference.py               # Multi-agent orchestration & multi-seed evaluation CLI
├── dashboard.py               # Interactive Streamlit + Plotly Operations HUD
├── test_env.py                # Environment smoke tests
├── test_determinism.py        # Seeded determinism checks
└── server/
    ├── __init__.py
    ├── app.py                 # FastAPI OpenEnv server (port 8000)
    ├── simulation.py          # Deterministic 4×4 traffic simulation engine
    ├── tasks.py               # Task definitions & scorers
    ├── traffic_environment.py # OpenEnv TrafficEnvironment implementation
    └── requirements.txt       # Server dependencies
```

---

## Getting Started

### Prerequisites
- Python **3.10+**
- Groq API key(s) from [console.groq.com](https://console.groq.com)

### 1. Install Dependencies
```bash
git clone -b multi-agent-dashboard https://github.com/SajivJess/openenv-traffic-incident-ai.git
cd openenv-traffic-incident-ai

python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -e .
```

### 2. Configure `.env`
```bash
cp .env.example .env
# Add your GROQ_API_KEYS in .env
```

### 3. Run the Backend & Streamlit Dashboard
- **Windows quick launch**:
  ```cmd
  start.bat
  ```
  (Launches FastAPI on `http://localhost:8000` and Streamlit HUD on `http://localhost:8501`; stop with `stop.bat`.)

- **Manual launch**:
  ```bash
  # Terminal 1: OpenEnv FastAPI server
  python -m server.app

  # Terminal 2: Streamlit HUD
  streamlit run dashboard.py --server.port 8501
  ```

### 4. Run Multi-Seed Inference & Smoke Tests
```bash
python test_env.py
python test_determinism.py
python inference.py --rounds 3 --seeds 42,7,21
```

---

## Environment Variables

Configure these in `.env` (never commit `.env`; see `.env.example`):

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEYS` | Yes (or `GROQ_API_KEY`) | — | Comma-separated Groq API keys for rotation (`gsk_...`) |
| `API_BASE_URL` | Optional | `https://api.groq.com/openai/v1` | OpenAI-compatible inference base URL |
| `ARCHITECT_MODEL` | Optional | `llama-3.3-70b-versatile` | Scenario Architect model ID |
| `COORDINATOR_MODEL` | Optional | `llama-3.1-8b-instant` | Response Coordinator model ID |
| `JUDGE_MODEL` | Optional | `llama-3.3-70b-versatile` | Oversight Judge model ID |
| `PORT` | Optional | `8000` | Port for FastAPI OpenEnv server (`server/app.py`) |
