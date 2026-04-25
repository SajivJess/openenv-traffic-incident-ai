# CityGrid: Multi-Agent RL-Inspired Traffic Crisis Management

## What problem does it solve?
Urban traffic management is a high-stakes, safety-critical domain where static rules fail during unpredictable crises. CityGrid provides an OpenEnv-compliant simulation where LLM agents must collaborate, negotiate, and self-improve to manage cascading traffic incidents under partial observability.

## How does the environment work?
CityGrid models a 4x4 urban intersection grid. It features a deterministic physics engine for vehicle flow, dynamic incident generation (accidents, sensor failures), and a multi-objective reward system. The environment simulates realistic constraints like signal cooldowns and partial detector data.

![Architecture Diagram](https://raw.githubusercontent.com/HackerHarish1419/OpenEnv/main/docs/architecture.png)

## The Three-Agent Architecture
Our system moves beyond single-agent LLM wrappers by implementing a specialized orchestration loop:

| Agent | Role | Input | Output |
|-------|------|-------|--------|
| **Scenario Architect** | Adversary | Performance History | Dynamic Crisis Config |
| **Response Coordinator** | Operator | Partial Grid State | Control Actions (JSON) |
| **Oversight Judge** | Evaluator | Global State + Action | Verdict & Corrective Feedback |

## Key Innovations
1. **Coalition Formation**: Agents can dynamically form coalitions and negotiate resource allocation when local congestion exceeds critical thresholds.
2. **Partial Observability**: The Response Coordinator only sees data from nearby sensors, forcing true reasoning under uncertainty.
3. **RLAIF Learning Loop**: Bad decisions flagged by the Oversight Judge are stored in a negative buffer, which triggers automated GRPO fine-tuning via Unsloth.
4. **Adaptive Difficulty**: The Architect increases scenario complexity (more accidents, fewer units) as the Coordinator's score improves.

## Performance & Scaling
Our evaluation shows that the multi-agent orchestration loop significantly improves safety metrics (collisions -40%) compared to a single-agent baseline. The oversight-guided fine-tuning allows the model to learn complex incident prioritization logic that is difficult to prompt-engineer.

![Reward Curve](curves.png)

## Links
- **Hugging Face Space**: [CityGrid Demo](https://huggingface.co/spaces/SajivJess2580/openenv-traffic-incident-ai)
- **GitHub Repository**: [HackerHarish1419/OpenEnv](https://github.com/HackerHarish1419/OpenEnv)
- **Training Notebook**: [GRPO with Unsloth](https://colab.research.google.com/...)
