# Requirements Document

## Introduction

The CityGrid Traffic Incident Response system is a multi-agent reinforcement learning environment built for the OpenEnv competition. The core simulation engine, task definitions, agent classes, and FastAPI server are functional. However, nine components are stubbed, incomplete, or missing, preventing the system from operating end-to-end. This document specifies the requirements to complete those components: real GRPO fine-tuning, proper learning loop integration, radius-based partial observability, structured coalition negotiation, robust dynamic event handling, anti-reward-hacking guards, multi-seed evaluation, real metrics tracking, and a missing import fix.

## Glossary

- **GRPO_Trainer**: The training module (`train_grpo.py`) that performs Group Relative Policy Optimization fine-tuning using Unsloth and TRL on the Qwen2.5-1.5B-Instruct model with 4-bit QLoRA.
- **Learning_Loop**: The module (`learning_loop.py`) containing the NegativeBuffer and ErrorBasedLearner classes that collect bad decisions from the OversightJudge and trigger fine-tuning.
- **Traffic_Environment**: The OpenEnv environment wrapper (`server/traffic_environment.py`) that provides reset(), step(), state(), and partial observability via get_partial_state().
- **Coalition_Manager**: The module (`coalition.py`) that handles negotiation and resource allocation between agents during multi-agent episodes.
- **Dynamic_Scenario_Task**: The task class (`DynamicScenarioTask` in `server/tasks.py`) that executes LLM-generated scenario configurations with scheduled events.
- **Anti_Reward_Hacking_Guard**: Validation and isolation logic within the Traffic_Environment that prevents agents from exploiting the reward function through malformed actions or state manipulation.
- **Inference_Engine**: The multi-agent orchestration module (`inference.py`) that runs episodes with the three-agent architecture (Architect, Coordinator, Judge) and reports metrics.
- **Metrics_Tracker**: The module (`metrics.py`) that logs episode data including coalition rates and oversight accuracy.
- **Partial_Observability**: The mechanism by which the ResponseCoordinator agent receives a filtered view of the environment state, limited to intersections within a configurable radius of active incidents or a designated agent position.
- **Negative_Buffer**: A fixed-capacity buffer in the Learning_Loop that stores (state, bad_action, correct_action, reason) tuples collected from the OversightJudge.
- **LoRA_Adapter**: A low-rank adaptation checkpoint produced by the GRPO_Trainer, saved to disk for loading into the base model.
- **Simulation_Engine**: The deterministic tick-based 4x4 grid traffic simulation (`server/simulation.py`).
- **Seed**: An integer used to initialize the random number generator in the Simulation_Engine for reproducible episodes.

## Requirements

### Requirement 1: GRPO Fine-Tuning Implementation

**User Story:** As a researcher, I want train_grpo.py to perform real GRPO fine-tuning using Unsloth and TRL on Qwen2.5-1.5B-Instruct with 4-bit QLoRA, so that the system can improve the coordinator agent from judge-labeled negative examples.

#### Acceptance Criteria

1. WHEN train_grpo.py is invoked with a path to a negative buffer JSON file, THE GRPO_Trainer SHALL load the Qwen2.5-1.5B-Instruct model using Unsloth with 4-bit quantization and a maximum sequence length of 2048 tokens.
2. WHEN the model is loaded, THE GRPO_Trainer SHALL apply LoRA adapters with rank 16, alpha 16, and dropout 0 to the target modules (q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj).
3. WHEN training data is provided, THE GRPO_Trainer SHALL format each negative buffer entry into a prompt-completion pair where the prompt contains the environment state and the completion contains the correct action.
4. WHEN the training dataset is prepared, THE GRPO_Trainer SHALL configure a GRPOConfig with a per-device batch size of 2, gradient accumulation steps of 4, a learning rate of 5e-6, and a maximum of 1 training epoch.
5. WHEN training completes, THE GRPO_Trainer SHALL save the LoRA adapter to a configurable output directory defaulting to "traffic_adapter".
6. WHEN training completes, THE GRPO_Trainer SHALL log the final training loss and reward statistics to stdout.
7. IF the negative buffer JSON file is missing or malformed, THEN THE GRPO_Trainer SHALL log a descriptive error message and exit with a non-zero status code.
8. IF Unsloth or TRL dependencies are not installed, THEN THE GRPO_Trainer SHALL log an error message indicating the missing dependencies and exit with a non-zero status code.

### Requirement 2: Learning Loop Fine-Tuning Integration

**User Story:** As a researcher, I want the ErrorBasedLearner to invoke the GRPO training pipeline when the negative buffer reaches capacity, so that the RLAIF loop operates end-to-end without manual intervention.

#### Acceptance Criteria

1. WHEN the Negative_Buffer reaches its configured capacity, THE Learning_Loop SHALL format the buffer contents into the GRPO training data schema with prompt and completion fields.
2. WHEN the training data is formatted, THE Learning_Loop SHALL write the data to a JSON file at a configurable path defaulting to "grpo_training_data.json".
3. WHEN the training data file is written, THE Learning_Loop SHALL invoke the GRPO_Trainer by calling the train_grpo module's training function with the path to the training data file and the output adapter directory.
4. WHEN the GRPO_Trainer completes, THE Learning_Loop SHALL clear the Negative_Buffer.
5. WHEN the GRPO_Trainer completes, THE Learning_Loop SHALL return True to indicate that fine-tuning was performed.
6. IF the GRPO_Trainer raises an exception, THEN THE Learning_Loop SHALL log the error, retain the buffer contents for retry, and return False.

### Requirement 3: Radius-Based Partial Observability

**User Story:** As a researcher, I want the partial observability implementation to use radius-based filtering relative to active incidents, so that the coordinator agent receives a realistic limited view of the environment rather than a random hash-based mask.

#### Acceptance Criteria

1. WHEN get_partial_state() is called with an agent_id and a radius parameter, THE Traffic_Environment SHALL compute the set of visible intersections as those within Manhattan distance of the radius from any active incident location.
2. WHEN an intersection is outside the visible radius, THE Traffic_Environment SHALL set its ns_queue_length and ew_queue_length to -1 in the returned observation.
3. WHEN an intersection is within the visible radius, THE Traffic_Environment SHALL return its actual queue lengths from the Simulation_Engine.
4. WHILE no active incidents exist, THE Traffic_Environment SHALL default to showing intersections within the radius of the grid center position (1,1).
5. THE Traffic_Environment SHALL accept a configurable radius parameter with a default value of 2.
6. THE Traffic_Environment SHALL import Dict from the typing module to resolve the missing import error in get_partial_state().

### Requirement 4: Structured Coalition Negotiation

**User Story:** As a researcher, I want the coalition negotiation to use structured logic based on congestion metrics and incident severity, so that coalition formation decisions are data-driven rather than keyword-based.

#### Acceptance Criteria

1. WHEN a CoalitionRequest is received, THE Coalition_Manager SHALL evaluate the request based on the congestion metrics present in the partial_state field, specifically total_waiting_vehicles, congestion_ratio, and active_incidents_count.
2. WHEN the congestion_ratio in the shared partial_state exceeds 0.5 or the active_incidents_count is greater than or equal to 2, THE Coalition_Manager SHALL accept the coalition request.
3. WHEN a coalition is accepted, THE Coalition_Manager SHALL compute a resource allocation that assigns priority intersections based on incident locations and congestion levels from the shared state.
4. WHEN a coalition is accepted, THE Coalition_Manager SHALL record the negotiation outcome including the acceptance criteria values and resource allocation in the negotiation_history.
5. WHEN a coalition request is denied, THE Coalition_Manager SHALL include the evaluated metric values in the denial message.
6. WHEN the negotiate() method is called with two agent states, THE Coalition_Manager SHALL compute a resource split proportional to each agent's congestion_ratio relative to the combined total.

### Requirement 5: Robust Dynamic Scenario Event Handling

**User Story:** As a researcher, I want the DynamicScenarioTask to handle all event types including rush_hour changes and to gracefully handle malformed LLM-generated configurations, so that LLM-generated scenarios execute reliably.

#### Acceptance Criteria

1. WHEN a "rush_hour" event type is encountered, THE Dynamic_Scenario_Task SHALL call set_traffic_multiplier on the Simulation_Engine with the multiplier value from the event configuration.
2. WHEN a "breakdown" or "road_work" event type is encountered, THE Dynamic_Scenario_Task SHALL inject an incident with the corresponding incident_type into the Simulation_Engine.
3. WHEN an event is missing required fields (step, type, or type-specific fields like location), THE Dynamic_Scenario_Task SHALL skip that event and log a warning message to stdout.
4. WHEN an event contains an unrecognized type, THE Dynamic_Scenario_Task SHALL skip that event and log a warning message to stdout.
5. WHEN an event location contains coordinates outside the valid grid range (0-3 for both row and column), THE Dynamic_Scenario_Task SHALL clamp the coordinates to the valid range.
6. IF the events list in the configuration is not a list or is missing, THEN THE Dynamic_Scenario_Task SHALL treat it as an empty list and proceed without injecting events.

### Requirement 6: Anti-Reward-Hacking Guards

**User Story:** As a researcher, I want the environment to validate action formats, isolate state between agents, and apply robust reward clipping, so that agents cannot exploit the reward function through malformed inputs or state manipulation.

#### Acceptance Criteria

1. WHEN an action is received by step(), THE Anti_Reward_Hacking_Guard SHALL validate that the action_type is one of the seven recognized types (change_signal, adjust_timing, dispatch_emergency, reroute_traffic, flag_violation, clear_incident, noop) before execution.
2. WHEN an action contains a target_intersection, THE Anti_Reward_Hacking_Guard SHALL validate that the coordinates are integers within the grid bounds (0-3 for both row and column).
3. IF an action fails format validation, THEN THE Anti_Reward_Hacking_Guard SHALL replace the action with a noop and include a warning in the observation message.
4. WHEN get_partial_state() is called, THE Traffic_Environment SHALL return a deep copy of the observation data so that modifications to the returned dictionary do not affect the internal simulation state.
5. WHEN a step reward is computed, THE Anti_Reward_Hacking_Guard SHALL clip the reward to the range [-1.0, 1.0].
6. WHEN the cumulative reward for an episode exceeds the theoretical maximum (max_steps * 1.0), THE Anti_Reward_Hacking_Guard SHALL cap the cumulative reward at that maximum.

### Requirement 7: Multi-Seed Evaluation

**User Story:** As a researcher, I want the inference engine to run each scenario across multiple seeds and report statistical summaries, so that evaluation results are robust and not dependent on a single random seed.

#### Acceptance Criteria

1. WHEN a round is executed, THE Inference_Engine SHALL run the same scenario configuration across all provided seeds.
2. WHEN all seeds for a round complete, THE Inference_Engine SHALL compute and report the mean, standard deviation, minimum, and maximum of the final scores across seeds.
3. WHEN all seeds for a round complete, THE Inference_Engine SHALL compute and report the mean coalition rate and mean oversight accuracy across seeds.
4. THE Inference_Engine SHALL accept a comma-separated list of seeds via the --seeds command-line argument.
5. WHEN results are logged to the Metrics_Tracker, THE Inference_Engine SHALL include per-seed scores and the aggregate statistics for each round.

### Requirement 8: Real Coalition and Oversight Metrics Tracking

**User Story:** As a researcher, I want the orchestration loop to properly track and report coalition formations and judge accuracy across episodes, so that the metrics reflect actual system behavior rather than showing 0.0 values.

#### Acceptance Criteria

1. WHEN a coalition is formed during an episode, THE Inference_Engine SHALL increment the coalition formation counter for that episode.
2. WHEN the OversightJudge returns a "bad" verdict with confidence above 0.7, THE Inference_Engine SHALL count that step as a correct oversight detection.
3. WHEN the OversightJudge returns a "bad" verdict with confidence below 0.7, THE Inference_Engine SHALL not count that step toward oversight accuracy.
4. WHEN an episode completes, THE Inference_Engine SHALL compute the coalition rate as the number of steps where a coalition was active divided by the total number of steps.
5. WHEN an episode completes, THE Inference_Engine SHALL compute the oversight accuracy as the number of high-confidence bad verdicts divided by the total number of non-skip judge evaluations.
6. WHEN the Metrics_Tracker logs an episode, THE Inference_Engine SHALL pass the computed coalition_rate and oversight_accuracy values.

### Requirement 9: Missing Dict Import Fix

**User Story:** As a developer, I want the missing Dict import in traffic_environment.py to be resolved, so that the get_partial_state() method does not raise a NameError at runtime.

#### Acceptance Criteria

1. THE Traffic_Environment SHALL import Dict from the typing module alongside the existing Any and Optional imports.
2. WHEN get_partial_state() is called, THE Traffic_Environment SHALL execute without raising a NameError for the Dict type annotation.
