# Contributing to CityGrid Traffic Incident Response Environment

Thank you for contributing! Please follow these guidelines to keep the multi-agent orchestration, Streamlit dashboard, and OpenEnv runtime portable, deterministic, and easy to test.

## Repository Branches

- **`main`**: Lightweight OpenEnv FastAPI server, Python client, deterministic 4x4 simulation engine, Docker/HF Spaces runtime, and single-agent evaluation (`inference.py`).
- **`multi-agent-dashboard`** *(this branch)*: Three-agent Groq orchestration (`agents.py`), coalition negotiation (`coalition.py`), adaptive difficulty (`difficulty.py`), RLAIF/GRPO loop (`learning_loop.py`, `train_grpo.py`), and Streamlit Operations HUD (`dashboard.py`).

## Local Development Setup

1. Fork and clone the repository:
   ```bash
   git clone -b multi-agent-dashboard https://github.com/SajivJess/openenv-traffic-incident-ai.git
   cd openenv-traffic-incident-ai
   ```
2. Create a Python 3.10+ virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
   # Linux / macOS:      source .venv/bin/activate
   pip install -e ".[dev]"
   ```
3. Copy `.env.example` to `.env` and add your `GROQ_API_KEYS` (never commit `.env` or API keys).

## Verification Checks

Run the environment and determinism suites before opening a pull request:

```bash
python test_env.py
python test_determinism.py
```

Launch the Streamlit dashboard locally to verify UI changes:

```bash
streamlit run dashboard.py --server.port 8501
```

## Pull Request Checklist

- Keep simulation randomness deterministic via `sim.rng` in `server/simulation.py`.
- Ensure `dashboard.py` continues to run in heuristic/manual mode when `GROQ_API_KEYS` is unset.
- Never commit `.env`, trained adapter weights (`traffic_adapter/`), evaluation JSON/CSV logs, or personal paths.
