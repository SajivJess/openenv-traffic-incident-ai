# Contributing to CityGrid Traffic Incident Response Environment

Thank you for contributing! Please follow these guidelines to keep the environment deterministic, OpenEnv-compliant, and easy for others to install and test.

## Repository Branches

- **`main`**: Lightweight OpenEnv FastAPI server, Python client, deterministic 4x4 simulation engine, Docker/HF Spaces runtime, and single-agent baseline evaluation (`inference.py`).
- **`multi-agent-dashboard`**: Full multi-agent orchestration (Scenario Architect, Response Coordinator, Oversight Judge), coalition negotiation, RLAIF negative buffer + GRPO fine-tuning (`train_grpo.py`), and Streamlit Operations HUD (`dashboard.py`).

## Local Setup

1. Fork and clone the repository.
2. Create a Python 3.10+ virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
   # Linux / macOS:      source .venv/bin/activate
   pip install -e ".[dev]"
   ```
3. Copy `.env.example` to `.env` before running LLM evaluation or multi-agent scripts. Never commit `.env` or real API keys.

## Running Verification Checks

Run the smoke and determinism suites before submitting a pull request:

```bash
python test_env.py
python test_determinism.py
pytest -q
```

Verify the OpenEnv FastAPI server starts and responds on `/health`:

```bash
python -m server.app
```

## Pull Request Guidelines

- Preserve seeded determinism in `server/simulation.py` and `server/tasks.py` (all randomness must flow through `sim.rng`).
- Keep OpenEnv reward bounds in `[-1.0, 1.0]` and task grader outputs within `(0, 1)` on `main` (`clamp_open_unit_interval`).
- Never hardcode personal file paths, LAN IPs, emails, or API tokens.
- Document any new environment variables in `.env.example` and `README.md`.
