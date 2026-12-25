# CityGrid: Multi-Agent RL-Inspired Traffic Crisis Management

## What Problem Does It Solve?
Urban traffic management is a high-stakes, safety-critical domain where static rules fail during unpredictable crises. CityGrid provides an OpenEnv-compliant simulation where LLM agents collaborate, negotiate coalitions, and improve from oversight feedback to manage cascading traffic incidents under partial observability.

## How the Environment Works
CityGrid models a 4×4 urban intersection grid with a deterministic physics engine for vehicle flow, dynamic incident generation (accidents, breakdowns, road work, sensor failures), and a multi-objective reward system simulating signal cooldowns, queue spillback, and offline loop detectors.

```mermaid
flowchart LR
    ENV["CityGrid 4x4 Environment<br/>(TrafficEnvironment)"] -->|Partial Obs| COORD["Response Coordinator<br/>(llama-3.1-8b-instant)"]
    COORD -->|Action JSON| ENV
    ENV -->|History| ARCH["Scenario Architect<br/>(llama-3.3-70b-versatile)"]
    ARCH -->|Dynamic Crisis| ENV
    ENV -->|Full State + Action| JUDGE["Oversight Judge<br/>(llama-3.3-70b-versatile)"]
    JUDGE -->|Bad Decisions| BUF["NegativeBuffer &<br/>GRPO Training (train_grpo.py)"]
```

## The Three-Agent Architecture

| Agent | Role | Input | Output |
| :--- | :--- | :--- | :--- |
| **Scenario Architect** | Adversary | Performance History | Dynamic Crisis Config |
| **Response Coordinator** | Operator | Partial Grid State | Control Actions (JSON) |
| **Oversight Judge** | Evaluator | Global State + Action | Verdict & Corrective Feedback |

## Key Innovations
1. **Coalition Formation**: Agents negotiate resource allocation when local congestion or concurrent incidents exceed configured thresholds (`coalition.py`).
2. **Partial Observability**: The Response Coordinator sees only Manhattan-radius sensor neighborhoods (`get_partial_state`), requiring reasoning under uncertainty.
3. **RLAIF Learning Loop**: Suboptimal actions flagged by the Oversight Judge are captured in `NegativeBuffer` and formatted for Unsloth + TRL GRPO fine-tuning (`train_grpo.py`).
4. **Adaptive Difficulty**: `DifficultyController` scales crisis severity as evaluation scores improve (`difficulty.py`).

## Repository
- **GitHub Repository**: [SajivJess/openenv-traffic-incident-ai](https://github.com/SajivJess/openenv-traffic-incident-ai/tree/multi-agent-dashboard)
