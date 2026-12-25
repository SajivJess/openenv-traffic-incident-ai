# CityGrid Traffic Incident Response Environment (Multi-Agent + Streamlit HUD)

<div align="center">

[![OpenEnv](https://img.shields.io/badge/OpenEnv-compatible-green?style=for-the-badge)](https://github.com/SajivJess/openenv-traffic-incident-ai)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-HUD-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![FastAPI](https://img.shields.io/badge/FastAPI-OpenEnv%20Server-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/License-BSD--3--Clause-lightgrey?style=for-the-badge)](LICENSE)

**Multi-agent LLM traffic operations simulation featuring a 3-agent Groq orchestration loop, coalition negotiation, RLAIF/GRPO learning loop, OpenEnv FastAPI server, and a live Streamlit + Plotly Operations HUD.**

</div>

---

## Table of Contents

- [Purpose & What Problem Does It Solve?](#purpose--what-problem-does-it-solve)
- [Innovation & Three-Agent Architecture](#innovation--three-agent-architecture)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Prerequisites & Step-by-Step Installation](#prerequisites--step-by-step-installation)
- [Step-by-Step How to Use](#step-by-step-how-to-use)
- [Environment Variables](#environment-variables)
- [Project Structure](#project-structure)
- [Contributing & License](#contributing--license)

---

## Purpose & What Problem Does It Solve?

Single-agent prompt wrappers struggle during cascading urban traffic emergencies where visibility is partial, sensors drop offline, and mistakes compound across intersections. Real-world operators also need observability into *why* an AI coordinator chose an action and a safe way to override or audit bad decisions.

The **`multi-agent-dashboard`** branch of **CityGrid Traffic Incident Response Environment** solves this by combining:
- **Role-specialized LLM agents** that generate adversarial scenarios, control signals/dispatches under partial observability, and audit every decision against full ground-truth state.
- **Interactive Operations HUD (`dashboard.py`)** allowing operators to watch live 4×4 grid states, inject accidents/breakdowns/road work, manually override signals or dispatch ambulances, and inspect judge reasoning — even running cleanly in heuristic/manual fallback mode without API keys.
- **Self-improvement loop (`learning_loop.py`, `train_grpo.py`)** capturing judge-flagged mistakes into a negative buffer for Unsloth + TRL GRPO fine-tuning.

> **Looking for the lightweight Docker / Hugging Face Spaces branch?** See [`main`](https://github.com/SajivJess/openenv-traffic-incident-ai/tree/main) (`git checkout main`).

---

## Innovation & Three-Agent Architecture

```text
  [Scenario Architect] ---> Dynamic Crisis Config ---> [TrafficEnvironment (4x4 Grid)]
   (llama-3.3-70b)                                         |                 ^
                                              Partial Obs  v                 | Action JSON
                                                    [Response Coordinator] --+
                                                     (llama-3.1-8b)
                                                           |
                                              Full State   v
  [NegativeBuffer -> GRPO Fine-Tuning] <--- Verdict --- [Oversight Judge]
                                                         (llama-3.3-70b)
```

- **Partial Observability (`get_partial_state`)**: Masks loop detectors outside a Manhattan radius from active incidents (`-1` queue values) so the Coordinator must reason under uncertainty.
- **Coalition Negotiation (`coalition.py`)**: Dynamically activates multi-agent resource sharing when `congestion_ratio > 0.5` or `active_incidents >= 2`.
- **Automatic Groq Key Rotation (`api_keys.py`)**: Thread-safe `GroqKeyRotator` cycles comma-separated `GROQ_API_KEYS` on `429` rate limits with per-key cooldowns.
- **4-Component Reward Shaping & Anti-Reward-Hacking (`rewards.py`, `server/traffic_environment.py`)**: Validates action schemas and bounds before stepping, penalizes unsafe actions, and clips step rewards to `[-1.0, 1.0]`.
- **RLAIF Negative Buffer + GRPO Training (`learning_loop.py`, `train_grpo.py`)**: Exports judge-corrected `(prompt, completion)` pairs to `grpo_training_data.json` and runs optional 4-bit QLoRA GRPO fine-tuning via Unsloth + TRL.

---

## Features

- **Interactive Streamlit HUD (`dashboard.py`)**: Real-time 4×4 city junction map (`Park Gate` through `Airport Link`), scenario presets (`Calm`, `Rush`, `Chaos`), live accident/breakdown injection, manual ambulance dispatch & signal override, AI reasoning inspector, event feed, and Plotly charts (Throughput, Congestion %, Active Incidents).
- **Multi-Seed Evaluation CLI (`inference.py`)**: Runs multi-round, multi-seed episodes (`--rounds`, `--seeds`, `--buffer-capacity`, `--output-file`) with adaptive difficulty (`difficulty.py`) and curve plotting (`metrics.py`).
- **OpenEnv HTTP/WebSocket Server (`server/app.py`)**: Exposes `/health`, `/reset`, `/step`, and `/state` with configurable CORS (`ALLOWED_ORIGINS`).
- **Benchmark & Dynamic Tasks (`server/tasks.py`)**: Includes `violation_detection`, `traffic_management`, `multi_incident_response`, and LLM-generated `dynamic_scenario`.

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Environment & API** | Python 3.10+, `openenv-core[core]>=0.2.2`, FastAPI, Uvicorn, Pydantic | OpenEnv server (`server/app.py`), schemas, and simulation engine |
| **Multi-Agent LLMs** | Groq OpenAI-compatible API (`openai>=1.0.0`), `python-dotenv` | 3-agent orchestration & round-robin key rotation (`api_keys.py`) |
| **Operations HUD** | Streamlit (`>=1.30.0`), Plotly (`>=5.18.0`) | Interactive 4×4 grid monitor and manual override UI (`dashboard.py`) |
| **RL Fine-Tuning (Optional)** | Unsloth, TRL, Datasets, PyTorch (`[training]` extra) | 4-bit QLoRA GRPO training over negative-buffer examples (`train_grpo.py`) |
| **Testing** | `pytest`, `test_env.py`, `test_determinism.py` | Smoke tests & seeded determinism checks |

---

## Prerequisites & Step-by-Step Installation

### Prerequisites
- **Python 3.10+** (Python 3.11 or 3.12 recommended) and `pip`
- **Git**
- *(Optional, for LLM agents)* Free Groq API key(s) from [console.groq.com](https://console.groq.com) (the Streamlit dashboard also supports heuristic + manual mode without keys)

### Step 1: Clone the `multi-agent-dashboard` Branch
```bash
git clone -b multi-agent-dashboard https://github.com/SajivJess/openenv-traffic-incident-ai.git
cd openenv-traffic-incident-ai
```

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
*(Optional extras: `pip install -e ".[viz]"` for `matplotlib` reward curve plots, or `pip install -e ".[training]"` on a GPU machine for Unsloth/TRL GRPO training.)*

### Step 4: Configure Environment Variables
```bash
cp .env.example .env
# Windows PowerShell: Copy-Item .env.example .env
```
Edit `.env` and add one or more Groq keys in `GROQ_API_KEYS=gsk_...,gsk_...` (if left blank, `dashboard.py` runs in heuristic/manual mode).

---

## Step-by-Step How to Use

### 1. Run Smoke & Determinism Tests (No API Key Required)
```bash
python test_env.py
python test_determinism.py
```

### 2. Launch the Backend & Streamlit Operations HUD
- **Windows quick launch:**
  ```cmd
  start.bat
  ```
  Starts FastAPI on `http://localhost:8000` and Streamlit HUD on `http://localhost:8501`. Stop both anytime with `stop.bat`.
- **Cross-platform manual launch:**
  ```bash
  # Terminal 1: OpenEnv FastAPI server
  python -m server.app

  # Terminal 2: Streamlit Operations HUD
  streamlit run dashboard.py --server.port 8501
  ```

### 3. Operate the Streamlit Dashboard (`http://localhost:8501`)
1. Choose a scenario (`Calm City`, `Rush Hour`, or `Emergency Chaos`) in the top bar and click **RUN SMART DEMO** (or **RESET** + **SINGLE STEP**).
2. Watch the 4×4 **CITY GRID** update signal lights, queue counts, active accidents, and ambulance ETAs in real time.
3. Use the **CONTROLS** sidebar to inject an incident (`Accident`, `Breakdown`, `Road Work`) at any junction, or manually dispatch an ambulance / flip a signal phase under **MANUAL OVERRIDE**.
4. Inspect **AI REASONING**, **LIVE FEED**, **LEARNING PROGRESS**, and the live **Throughput / Congestion % / Active Incidents** Plotly charts below.

### 4. Run Multi-Agent CLI Evaluation (`inference.py`)
With `GROQ_API_KEYS` configured in `.env`:
```bash
python inference.py --rounds 3 --seeds 42,7,21 --buffer-capacity 10 --output-file metrics.json
```

### 5. Run Offline GRPO Fine-Tuning (`train_grpo.py`, Optional GPU)
Once `learning_loop.py` generates `grpo_training_data.json`:
```bash
python train_grpo.py --data grpo_training_data.json --output traffic_adapter
```

---

## Environment Variables

Configure these in `.env` (see [`.env.example`](.env.example); never commit `.env`):

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEYS` | Required for LLM agents | *(empty)* | Comma-separated Groq API keys for rotation (`gsk_...`) |
| `GROQ_API_KEY` | Alternative to `GROQ_API_KEYS` | — | Single Groq API key fallback |
| `API_BASE_URL` | Optional | `https://api.groq.com/openai/v1` | OpenAI-compatible inference base URL |
| `ARCHITECT_MODEL` | Optional | `llama-3.3-70b-versatile` | Scenario Architect model ID |
| `COORDINATOR_MODEL` | Optional | `llama-3.1-8b-instant` | Response Coordinator model ID |
| `JUDGE_MODEL` | Optional | `llama-3.3-70b-versatile` | Oversight Judge model ID |
| `PORT` | Optional | `8000` | Port for FastAPI OpenEnv server (`server/app.py`) |
| `ALLOWED_ORIGINS` | Optional | `http://localhost:5173,http://localhost:3000,http://localhost:8501` | Comma-separated CORS origins for FastAPI |

---

## Project Structure

```text
openenv-traffic-incident-ai/
├── .env.example               # Template for Groq keys, models, port, and CORS origins
├── .gitignore                 # Excludes .env*, .venv/, frontend/, .kiro/, logs, weights
├── CONTRIBUTING.md            # Contributor setup & PR checklist
├── Dockerfile                 # Container image for OpenEnv server
├── LICENSE                    # BSD 3-Clause License
├── openenv.yaml               # OpenEnv manifest
├── pyproject.toml             # Package configuration & extras ([dev], [training], [viz])
├── README.md                  # Multi-agent & dashboard documentation
├── blog_post.md               # Architecture overview & technical write-up
├── start.bat / stop.bat       # Windows launch & teardown scripts (FastAPI + Streamlit)
├── __init__.py                # Package exports
├── models.py                  # TrafficAction, TrafficObservation, Coalition schemas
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
    ├── app.py                 # FastAPI OpenEnv server
    ├── simulation.py          # Deterministic 4×4 traffic simulation engine
    ├── tasks.py               # Task definitions & scorers (including DynamicScenarioTask)
    ├── traffic_environment.py # OpenEnv TrafficEnvironment with partial observability
    └── requirements.txt       # Server dependencies
```

---

## Contributing & License

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

This project is licensed under the **BSD 3-Clause License** — see [LICENSE](LICENSE) for details.
