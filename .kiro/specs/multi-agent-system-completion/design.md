# Design Document: Multi-Agent System Completion

## Overview

This design completes nine incomplete or stubbed components in the CityGrid Traffic Incident Response multi-agent system. The system is a reinforcement learning environment where three LLM agents — ScenarioArchitect, ResponseCoordinator, and OversightJudge — collaborate and compete within a deterministic 4×4 traffic grid simulation. The agents are powered by Groq-hosted Llama models via the OpenAI-compatible API.

The changes span six files and touch the training pipeline, environment logic, agent orchestration, coalition negotiation, and metrics tracking. The design preserves all existing interfaces (OpenEnv `Environment`, Pydantic models, FastAPI endpoints) and introduces no new external services or infrastructure.

### Groq Model Stack

| Agent | Model | Rationale |
|---|---|---|
| ScenarioArchitect | `llama-3.3-70b-versatile` | Complex reasoning for scenario generation |
| ResponseCoordinator | `llama-3.1-8b-instant` | Fast inference for per-step action selection |
| OversightJudge | `llama-3.3-70b-versatile` | Strong logic for action evaluation |

All three agents use the Groq API base (`https://api.groq.com/openai/v1`) with automatic key rotation via environment variables.

### Files Modified

| File | Change Summary |
|---|---|
| `train_grpo.py` | Replace placeholder with real Unsloth/TRL GRPO pipeline |
| `learning_loop.py` | Integrate real fine-tuning trigger via `train_grpo` module |
| `server/traffic_environment.py` | Radius-based partial obs, Dict import, action validation, deep copy |
| `coalition.py` | Metric-based negotiation replacing keyword heuristic |
| `server/tasks.py` | Robust event handling for all types in DynamicScenarioTask |
| `inference.py` | Multi-seed evaluation, real metrics, Groq model defaults |

## Architecture

### System Architecture

```mermaid
graph TB
    subgraph "Inference Engine (inference.py)"
        ORCH[Orchestration Loop]
        MSEED[Multi-Seed Runner]
    end

    subgraph "Agent Layer"
        SA[ScenarioArchitect<br/>llama-3.3-70b-versatile]
        RC[ResponseCoordinator<br/>llama-3.1-8b-instant]
        OJ[OversightJudge<br/>llama-3.3-70b-versatile]
    end

    subgraph "Environment Layer"
        ENV[TrafficEnvironment]
        SIM[TrafficSimulation]
        TASKS[Task Registry]
        DST[DynamicScenarioTask]
    end

    subgraph "Support Modules"
        COAL[CoalitionManager]
        DIFF[DifficultyController]
        LEARN[ErrorBasedLearner]
        GRPO[GRPO Trainer]
        MET[MetricsTracker]
    end

    MSEED --> ORCH
    ORCH --> SA
    ORCH --> RC
    ORCH --> OJ
    ORCH --> ENV
    ORCH --> COAL
    ORCH --> DIFF
    ORCH --> LEARN
    ORCH --> MET

    SA -->|scenario config| DST
    RC -->|action| ENV
    OJ -->|verdict| LEARN
    LEARN -->|buffer full| GRPO
    ENV --> SIM
    ENV --> TASKS
    DST --> SIM

    COAL -->|resource allocation| ORCH
    DIFF -->|difficulty + config| SA
```

### Data Flow Per Episode

```mermaid
sequenceDiagram
    participant MSR as Multi-Seed Runner
    participant ORCH as Orchestrator
    participant SA as ScenarioArchitect
    participant ENV as TrafficEnvironment
    participant RC as ResponseCoordinator
    participant OJ as OversightJudge
    participant COAL as CoalitionManager
    participant LEARN as ErrorBasedLearner

    MSR->>ORCH: run_episode(seed, round)
    ORCH->>SA: generate_scenario(difficulty, config, history)
    SA-->>ORCH: scenario_config
    ORCH->>ENV: reset(seed, task_config=scenario_config)
    ENV-->>ORCH: initial observation

    loop Each Step
        ORCH->>ENV: get_partial_state(agent_id, radius=2)
        ENV-->>ORCH: filtered observation (deep copy)
        ORCH->>ORCH: validate_action_format()
        ORCH->>RC: select_action(partial_obs, coalition_active)
        RC-->>ORCH: action_dict
        
        alt Coalition Requested
            ORCH->>COAL: handle_request(metrics-based)
            COAL-->>ORCH: accept/deny with resource allocation
        end

        ORCH->>OJ: evaluate(full_state, action)
        OJ-->>ORCH: verdict + confidence

        alt Bad verdict, confidence > 0.7
            ORCH->>LEARN: collect_from_judge(state, action, verdict)
        end

        ORCH->>ENV: step(validated_action)
        ENV-->>ORCH: observation (reward clipped to [-1, 1])
    end

    ORCH-->>MSR: episode_result
    MSR->>MSR: aggregate stats (mean, std, min, max)
```

## Components and Interfaces

### 1. GRPO Trainer (`train_grpo.py`)

**Requirement 1** — Replace the placeholder with a real Unsloth/TRL GRPO training pipeline.

#### Interface

```python
def train_grpo(
    data_path: str = "grpo_training_data.json",
    output_dir: str = "traffic_adapter",
    max_seq_length: int = 2048,
    lora_rank: int = 16,
    lora_alpha: int = 16,
    learning_rate: float = 5e-6,
    batch_size: int = 2,
    gradient_accumulation_steps: int = 4,
    num_epochs: int = 1,
) -> None:
    """Run GRPO fine-tuning on negative buffer data.
    
    Raises:
        SystemExit: If data file is missing/malformed or dependencies unavailable.
    """
```

#### Design Details

1. **Dependency check**: On import, attempt `from unsloth import FastLanguageModel` and `from trl import GRPOTrainer, GRPOConfig`. If either fails, print an error message naming the missing package and call `sys.exit(1)`.

2. **Data loading**: Read `data_path` as JSON. Validate it is a non-empty list of dicts each containing `state`, `bad_action`, `correct_action`, and `reason` keys. On failure, print a descriptive error and `sys.exit(1)`.

3. **Model loading**: Use `FastLanguageModel.from_pretrained("Qwen/Qwen2.5-1.5B-Instruct", max_seq_length=2048, load_in_4bit=True)`.

4. **LoRA configuration**: Apply via `FastLanguageModel.get_peft_model()` with:
   - `r=16`, `lora_alpha=16`, `lora_dropout=0`
   - `target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]`

5. **Dataset formatting**: Each negative buffer entry becomes a training example:
   - **Prompt**: `"Environment state:\n{json.dumps(entry['state'])}\n\nThe previous action was incorrect: {entry['reason']}\n\nWhat is the correct action?"`
   - **Completion**: `json.dumps(entry['correct_action'])`
   
   Wrap into a HuggingFace `Dataset` object.

6. **GRPO training**: Configure `GRPOConfig` with the specified hyperparameters. The reward function for GRPO compares generated actions against the `correct_action` using JSON structural similarity. Instantiate `GRPOTrainer` and call `trainer.train()`.

7. **Save and log**: Save LoRA adapter via `model.save_pretrained(output_dir)`. Print final training loss and reward statistics to stdout.

### 2. Learning Loop Integration (`learning_loop.py`)

**Requirement 2** — Wire `ErrorBasedLearner.trigger_finetuning()` to call the real GRPO trainer.

#### Interface Changes

```python
class ErrorBasedLearner:
    def __init__(
        self,
        buffer_capacity: int = 10,
        training_data_path: str = "grpo_training_data.json",
        adapter_output_dir: str = "traffic_adapter",
    ): ...

    def trigger_finetuning(self) -> bool:
        """Trigger GRPO fine-tuning if buffer is full.
        
        Returns True if fine-tuning was performed, False otherwise.
        On trainer error, logs the exception and retains buffer for retry.
        """
```

#### Design Details

1. **Format training data**: Convert each buffer entry into the prompt/completion schema expected by `train_grpo`:
   ```python
   training_data = []
   for entry in self.buffer.buffer:
       training_data.append({
           "prompt": f"Environment state:\n{json.dumps(entry['state'])}\n\n"
                     f"The previous action was incorrect: {entry['reason']}\n\n"
                     f"What is the correct action?",
           "completion": json.dumps(entry['correct_action']),
           # Also keep raw fields for GRPO reward function
           "state": entry["state"],
           "bad_action": entry["bad_action"],
           "correct_action": entry["correct_action"],
           "reason": entry["reason"],
       })
   ```

2. **Write to disk**: Save `training_data` to `self.training_data_path` as JSON.

3. **Invoke trainer**: Call `train_grpo.train_grpo(data_path=self.training_data_path, output_dir=self.adapter_output_dir)` inside a try/except block.

4. **On success**: Clear the buffer, return `True`.

5. **On failure**: Log the exception with `print(f"Fine-tuning failed: {e}")`, do NOT clear the buffer (retain for retry), return `False`.

### 3. Radius-Based Partial Observability (`server/traffic_environment.py`)

**Requirements 3 and 9** — Replace hash-based masking with radius-based filtering; fix missing `Dict` import.

#### Interface

```python
def get_partial_state(self, agent_id: str, radius: int = 2) -> Dict[str, Any]:
    """Returns a partial view of the environment for the given agent.
    
    Visible intersections are those within Manhattan distance `radius`
    of any active incident. If no incidents exist, defaults to radius
    around grid center (1, 1).
    
    Returns a deep copy — modifications do not affect internal state.
    """
```

#### Design Details

1. **Import fix**: Add `Dict` to the existing `from typing import Any, Optional` import line, making it `from typing import Any, Dict, Optional`.

2. **Compute visibility centers**: Collect `(row, col)` of all active (unresolved) incidents from `self._sim.incidents`. If empty, use `[(1, 1)]` as the default center.

3. **Compute visible set**: For each center, mark all `(r, c)` where `abs(r - center_r) + abs(c - center_c) <= radius` as visible.

4. **Build filtered observation**: Call `self._build_observation(reward=0, done=self._done, message="")` and convert to dict via `.model_dump()`. Deep copy the result using `copy.deepcopy()`. For each cell in `grid_state`, if `(row, col)` is NOT in the visible set, set `ns_queue_length = -1` and `ew_queue_length = -1`.

5. **Return deep copy**: The deep copy ensures the caller cannot mutate internal simulation state (Requirement 6.4).

### 4. Action Validation Guards (`server/traffic_environment.py`)

**Requirement 6** — Anti-reward-hacking guards.

#### Design Details

1. **Action type validation**: Before executing any action in `_execute_action()`, check that `action_type` is in the set `{"change_signal", "adjust_timing", "dispatch_emergency", "reroute_traffic", "flag_violation", "clear_incident", "noop"}`. If not, replace with `noop` and set a warning message.

2. **Coordinate validation**: If `target_intersection` is provided, validate both values are integers in range `[0, 3]`. If invalid, replace action with `noop` and set a warning.

3. **Reward clipping**: Already present (`max(-1.0, min(1.0, reward))`). Ensure it remains.

4. **Cumulative reward cap**: In the step loop, after adding `step_reward` to `_cumulative_reward`, cap it: `self._cumulative_reward = min(self._cumulative_reward, self._task.max_steps * 1.0)`.

5. **Validation method**:
   ```python
   def _validate_action(self, action: dict) -> tuple[dict, str]:
       """Validate action format. Returns (validated_action, warning_msg)."""
   ```

### 5. Structured Coalition Negotiation (`coalition.py`)

**Requirement 4** — Replace keyword heuristic with metric-based logic.

#### Interface (unchanged externally)

```python
class CoalitionManager:
    def handle_request(self, request: CoalitionRequest) -> CoalitionResponse: ...
    def negotiate(self, agent_a_state: Dict[str, Any], agent_b_state: Dict[str, Any]) -> Dict[str, Any]: ...
```

#### Design Details

1. **Metric extraction**: From `request.partial_state`, extract:
   - `congestion_ratio` from `global_metrics.congestion_ratio` (default 0.0)
   - `active_incidents_count` from `global_metrics.active_incidents_count` (default 0)
   - `total_waiting_vehicles` from `global_metrics.total_waiting_vehicles` (default 0)

2. **Acceptance criteria**: Accept if `congestion_ratio > 0.5` OR `active_incidents_count >= 2`.

3. **Resource allocation on accept**: Identify priority intersections from incident locations in `active_incidents` list. Build allocation dict:
   ```python
   {
       "priority_intersections": [(inc["location"][0], inc["location"][1]) for inc in active_incidents],
       "congestion_ratio": congestion_ratio,
       "total_waiting_vehicles": total_waiting_vehicles,
   }
   ```

4. **Negotiation history**: Append a record with timestamp, acceptance boolean, metric values, and resource allocation.

5. **Denial message**: Include the evaluated metric values: `f"Denied: congestion_ratio={congestion_ratio:.3f}, active_incidents={active_incidents_count}"`.

6. **negotiate() method**: Compute proportional resource split:
   ```python
   total = a_congestion + b_congestion
   if total == 0:
       split = 0.5
   else:
       split = a_congestion / total
   ```
   Return priority zones based on which agent has higher congestion in each grid quadrant.

### 6. Robust Dynamic Scenario Event Handling (`server/tasks.py`)

**Requirement 5** — Handle all event types and malformed configs gracefully.

#### Design Details

1. **Event type handlers**: Extend `inject_scheduled_events()` to handle:
   - `"accident"` → `sim.inject_incident(row, col, "accident", severity)` (existing)
   - `"breakdown"` → `sim.inject_incident(row, col, "breakdown", severity)`
   - `"road_work"` → `sim.inject_incident(row, col, "road_work", severity)`
   - `"sensor_failure"` → `sim.disable_sensors(locations)` (existing)
   - `"violation"` → `sim.inject_violation(row, col, violation_type)` (existing)
   - `"rush_hour"` → `sim.set_traffic_multiplier(event.get("multiplier", 2.0))`

2. **Validation per event**: Before processing, check:
   - `"step"` key exists and is an integer
   - `"type"` key exists and is a string
   - For location-based events: `"location"` exists and is a list of 2 integers
   - For `"sensor_failure"`: `"locations"` exists and is a list
   
   If validation fails, `print(f"Warning: Skipping malformed event: {event}")` and continue.

3. **Coordinate clamping**: For any location coordinates, clamp to `[0, GRID_ROWS-1]` and `[0, GRID_COLS-1]`:
   ```python
   row = max(0, min(event["location"][0], GRID_ROWS - 1))
   col = max(0, min(event["location"][1], GRID_COLS - 1))
   ```

4. **Events list safety**: In `__init__` and `inject_scheduled_events`, guard:
   ```python
   events = self.config.get("events", [])
   if not isinstance(events, list):
       events = []
   ```

### 7. Multi-Seed Evaluation and Groq Configuration (`inference.py`)

**Requirements 7, 8** — Multi-seed evaluation, real metrics tracking, Groq model defaults.

#### Design Details

**Configuration updates**:
```python
API_BASE_URL = os.getenv("API_BASE_URL", "https://api.groq.com/openai/v1")
API_KEY = os.getenv("GROQ_API_KEY") or os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY", "")

ARCHITECT_MODEL = os.getenv("ARCHITECT_MODEL", "llama-3.3-70b-versatile")
COORDINATOR_MODEL = os.getenv("COORDINATOR_MODEL", "llama-3.1-8b-instant")
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "llama-3.3-70b-versatile")
```

**Multi-seed runner**:
```python
def run_multi_seed_round(
    client, env, architect, coordinator, judge, coalition,
    difficulty_ctrl, learner, seeds: List[int], round_num: int
) -> Dict[str, Any]:
    """Run the same scenario across all seeds, return aggregate stats."""
```

For each round:
1. Generate scenario config once (from architect).
2. Run `run_multi_agent_episode()` for each seed with the same scenario config.
3. Collect per-seed results: `score`, `total_reward`, `coalition_rate`, `oversight_accuracy`.
4. Compute aggregates: `mean`, `std`, `min`, `max` of scores using `statistics.mean()` and `statistics.stdev()`.
5. Report to `MetricsTracker` with per-seed scores and aggregate stats.

**Real metrics tracking** (Requirement 8):
- `coalition_rate`: Track steps where coalition is active (not just formation events). Compute as `coalition_active_steps / total_steps`.
- `oversight_accuracy`: Track total non-skip judge evaluations and high-confidence bad verdicts. Compute as `high_confidence_bad_count / total_non_skip_evaluations`.
- Pass these computed values to `metrics_tracker.log_episode()`.

**Client initialization** (remove OpenRouter-specific headers for Groq):
```python
client = OpenAI(
    base_url=API_BASE_URL,
    api_key=API_KEY,
)
```

## Data Models

### Training Data Schema (GRPO)

```python
# Each entry in grpo_training_data.json
{
    "prompt": str,           # Formatted state + error context
    "completion": str,       # JSON-serialized correct action
    "state": dict,           # Raw environment state
    "bad_action": dict,      # The incorrect action taken
    "correct_action": dict,  # Judge-provided correct action
    "reason": str,           # Why the action was bad
}
```

### Coalition Negotiation Record

```python
{
    "timestamp": int,                    # Step number
    "accepted": bool,                    # Whether coalition was formed
    "congestion_ratio": float,           # Evaluated metric
    "active_incidents_count": int,       # Evaluated metric
    "total_waiting_vehicles": int,       # Evaluated metric
    "resource_allocation": dict | None,  # Priority intersections if accepted
}
```

### Multi-Seed Round Result

```python
{
    "round": int,
    "difficulty": str,
    "scenario_name": str,
    "per_seed_results": [
        {
            "seed": int,
            "score": float,
            "total_reward": float,
            "coalition_rate": float,
            "oversight_accuracy": float,
            "steps": int,
        }
    ],
    "aggregate": {
        "mean_score": float,
        "std_score": float,
        "min_score": float,
        "max_score": float,
        "mean_coalition_rate": float,
        "mean_oversight_accuracy": float,
    }
}
```

### Dynamic Scenario Event Schema

```python
# Valid event types and their required fields
{
    "step": int,                          # Required for all
    "type": str,                          # Required: accident|breakdown|road_work|sensor_failure|violation|rush_hour
    "location": [int, int],               # Required for: accident, breakdown, road_work, violation
    "severity": str,                      # Required for: accident, breakdown, road_work
    "locations": [[int, int], ...],       # Required for: sensor_failure
    "violation_type": str,                # Required for: violation
    "multiplier": float,                  # Required for: rush_hour
}
```

