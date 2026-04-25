# Requirements Document

## Introduction

The React Dashboard is a judge-facing demo tool for the CityGrid Traffic Incident Response hackathon project. It provides a real-time visual interface to a 4×4 traffic intersection grid simulation, allowing judges to observe multi-agent decision-making, trigger incidents, view live metrics, and control simulation flow. The frontend communicates with an existing FastAPI backend on port 8000.

The MVP includes four modules: Grid Visualization, Control Panel, Agent Logs, and Metrics Dashboard. Four stretch modules (Multi-Agent View, Learning Visualization, Scenario Builder, Manual Mode) are optional.

## Glossary

- **Dashboard**: The top-level single-page application that composes all panels into a responsive layout
- **Grid**: The 4×4 visual representation of traffic intersections
- **Cell**: A single intersection within the Grid, displaying signal phase, queue lengths, incident status, and sensor health
- **ControlPanel**: The left sidebar providing simulation controls, incident creation, and event triggers
- **LogsPanel**: The right sidebar displaying a scrollable, color-coded stream of agent actions and judge evaluations
- **MetricsPanel**: The center-bottom area showing live charts and stat cards for simulation performance
- **AgentPanel**: (Stretch) Cards showing the current state and last action of each of the three agents
- **LearningPanel**: (Stretch) Visualization of the RLAIF learning loop
- **SimulationStore**: The Zustand-based global state store managing all simulation data and UI state
- **Backend**: The existing FastAPI server running on port 8000 exposing POST /reset, POST /step, GET /state, GET /health
- **Observation**: The TrafficObservation response returned by the Backend after reset or step calls
- **IntersectionState**: Data model representing the state of a single intersection (signal phase, queues, incidents, sensor status)
- **Incident**: A traffic event (accident, breakdown, road_work) with severity, location, and resolution status
- **GlobalMetrics**: Aggregate performance metrics across the entire grid (throughput, wait time, congestion, etc.)
- **LogEntry**: A single log record containing step number, agent name, action description, verdict, and confidence
- **QUEUE_CAPACITY**: The maximum queue length per intersection direction, defined as 20

## Requirements

### Requirement 1: Grid Visualization

**User Story:** As a judge, I want to see a visual 4×4 grid of traffic intersections, so that I can observe the state of the simulation at a glance.

#### Acceptance Criteria

1. THE Grid SHALL render exactly 16 Cell components arranged in a 4×4 layout
2. WHEN the SimulationStore provides updated gridState, THE Grid SHALL re-render only the Cells whose IntersectionState has changed
3. WHEN a judge clicks a Cell, THE Grid SHALL set that Cell as the selected Cell in the SimulationStore
4. WHEN a judge hovers over a Cell, THE Grid SHALL display a tooltip or highlight indicating the Cell coordinates

### Requirement 2: Cell Rendering

**User Story:** As a judge, I want each intersection cell to clearly show signal phase, queue lengths, incident status, and sensor health, so that I can quickly assess intersection conditions.

#### Acceptance Criteria

1. THE Cell SHALL display a colored signal indicator: green for NS_GREEN, red for ALL_RED, yellow for EW_GREEN, and a distinct color for ALL_GREEN
2. WHEN the IntersectionState has ns_queue_length and ew_queue_length values, THE Cell SHALL render two queue bars with width proportional to queue_length divided by QUEUE_CAPACITY
3. WHEN the IntersectionState has has_active_incident set to true, THE Cell SHALL display a pulsing incident badge
4. WHEN the Incident severity is minor, THE Cell SHALL color the incident badge yellow; WHEN major, orange; WHEN critical, red
5. WHEN the IntersectionState has sensor_online set to false, THE Cell SHALL apply a blur or dimming overlay to indicate degraded data
6. WHEN the IntersectionState has ns_queue_length or ew_queue_length equal to -1, THE Cell SHALL display a sensor-offline indicator instead of a queue bar
7. WHEN Cell state changes occur, THE Cell SHALL animate transitions using Framer Motion

### Requirement 3: Control Panel

**User Story:** As a judge, I want simulation controls and incident creation tools, so that I can drive the demo and test agent responses to various scenarios.

#### Acceptance Criteria

1. THE ControlPanel SHALL provide Start, Pause/Resume, Reset, and Single Step buttons for simulation flow control
2. WHEN the SimulationStore status is "idle", THE ControlPanel SHALL disable Pause/Resume and Single Step buttons
3. WHEN the SimulationStore status is "running", THE ControlPanel SHALL enable Pause/Resume and Single Step buttons
4. WHEN a judge clicks Reset, THE ControlPanel SHALL call POST /reset on the Backend with the configured seed and task_name
5. WHEN a judge fills the incident creation form and submits, THE ControlPanel SHALL dispatch an incident injection action via POST /step with the selected type, severity, and location
6. THE ControlPanel SHALL constrain incident type to "accident", "breakdown", or "road_work" via a dropdown
7. THE ControlPanel SHALL constrain incident severity to "minor", "major", or "critical" via a dropdown
8. THE ControlPanel SHALL constrain incident location to valid grid coordinates [0-3, 0-3] via a coordinate selector
9. THE ControlPanel SHALL display the current step count and simulation status

### Requirement 4: Agent Logs

**User Story:** As a judge, I want a scrollable log of agent actions and evaluations, so that I can follow the decision-making process step by step.

#### Acceptance Criteria

1. WHEN a new LogEntry is added to the SimulationStore, THE LogsPanel SHALL append it and auto-scroll to the latest entry
2. THE LogsPanel SHALL color-code entries: green border for verdict "good", red border for verdict "bad", neutral for "skip"
3. WHEN a LogEntry represents a Judge correction (overriding the Coordinator), THE LogsPanel SHALL visually highlight that entry
4. THE LogsPanel SHALL support filtering log entries by agent type (Architect, Coordinator, Judge)
5. WHEN the log exceeds 200 entries, THE LogsPanel SHALL use virtualized scrolling to maintain rendering performance

### Requirement 5: Metrics Dashboard

**User Story:** As a judge, I want live charts and stat cards showing simulation performance, so that I can evaluate how well the agents are managing traffic.

#### Acceptance Criteria

1. THE MetricsPanel SHALL render line charts for cumulative score over time, total throughput over time, and congestion ratio over time using Recharts
2. WHEN a simulation step completes, THE MetricsPanel SHALL append the new GlobalMetrics snapshot to the metricsHistory and update all charts
3. THE MetricsPanel SHALL display stat cards for: current step, total reward, active incidents count, average wait time, and collisions
4. WHEN metricsHistory is empty, THE MetricsPanel SHALL display placeholder content indicating no data is available yet

### Requirement 6: Zustand Store and State Management

**User Story:** As a developer, I want a centralized state store that manages simulation data and UI state, so that all components stay synchronized with the backend.

#### Acceptance Criteria

1. WHEN the reset action is called, THE SimulationStore SHALL send POST /reset to the Backend and populate gridState, activeIncidents, globalMetrics, and logs from the Observation response
2. WHEN the stepSimulation action is called, THE SimulationStore SHALL send POST /step to the Backend and update all state fields from the Observation response
3. WHEN the stepSimulation action is called, THE SimulationStore SHALL append the new GlobalMetrics to metricsHistory
4. THE SimulationStore SHALL maintain a logs array where each entry conforms to the LogEntry interface
5. WHEN togglePause is called during "running" status, THE SimulationStore SHALL set status to "paused"; WHEN called during "paused" status, THE SimulationStore SHALL set status to "running"

### Requirement 7: API Client

**User Story:** As a developer, I want a typed Axios client that communicates with the backend, so that all API calls are consistent and type-safe.

#### Acceptance Criteria

1. THE API Client SHALL expose functions for POST /reset, POST /step, GET /state, and GET /health matching the Backend's request/response types
2. WHEN the Backend returns a successful response, THE API Client SHALL parse it into the corresponding TypeScript interface (TrafficObservation, StateResponse)
3. IF the Backend returns a 4xx or 5xx error, THEN THE API Client SHALL throw a typed error containing the HTTP status code and response message

### Requirement 8: Error Handling — Backend Unreachable

**User Story:** As a judge, I want clear feedback when the backend is unavailable, so that I know the system is not silently broken.

#### Acceptance Criteria

1. IF the Backend is unreachable (GET /health fails), THEN THE Dashboard SHALL display a persistent banner stating "Backend unavailable — check that the server is running on port 8000"
2. WHILE the Backend is unreachable, THE ControlPanel SHALL disable all action buttons
3. WHEN the Backend becomes reachable again (GET /health succeeds), THE Dashboard SHALL dismiss the banner and re-enable controls
4. WHILE the Backend is unreachable, THE Dashboard SHALL retry the health check every 5 seconds

### Requirement 9: Error Handling — Step Failure

**User Story:** As a judge, I want the simulation to pause gracefully if a step fails, so that I don't lose context or get confused by stale data.

#### Acceptance Criteria

1. IF POST /step returns a 4xx or 5xx error during a running simulation, THEN THE SimulationStore SHALL automatically pause the simulation
2. IF POST /step fails, THEN THE Dashboard SHALL display an error toast with the Backend's error message
3. IF POST /step fails, THEN THE LogsPanel SHALL log the error as a system-level entry

### Requirement 10: State Synchronization

**User Story:** As a judge, I want the frontend to stay in sync with the backend, so that I always see accurate simulation data.

#### Acceptance Criteria

1. WHILE the simulation status is "idle" or "paused", THE Dashboard SHALL poll GET /state every 10 seconds to detect state drift
2. IF the step_count from GET /state does not match the SimulationStore step, THEN THE Dashboard SHALL display a warning and offer a "Sync State" button
3. WHEN the judge clicks "Sync State", THE Dashboard SHALL call GET /state and re-fetch the full observation to reconcile

### Requirement 11: Dashboard Layout

**User Story:** As a judge, I want a well-organized dark-themed layout, so that the demo looks polished and information is easy to find.

#### Acceptance Criteria

1. THE Dashboard SHALL use a CSS Grid layout with three columns: left sidebar (280px for ControlPanel), center (flexible width for Grid and MetricsPanel), and right sidebar (320px for LogsPanel)
2. THE Dashboard SHALL apply a dark theme with neon accent colors (green, red, yellow) using Tailwind CSS
3. WHEN the Space key is pressed, THE Dashboard SHALL toggle simulation pause/resume as a global keyboard shortcut

### Requirement 12: Performance

**User Story:** As a judge, I want the dashboard to remain responsive during rapid simulation steps, so that the demo runs smoothly.

#### Acceptance Criteria

1. THE Grid SHALL memoize Cell components so that only Cells with changed IntersectionState re-render
2. WHEN auto-stepping faster than 500ms intervals, THE MetricsPanel SHALL batch chart updates to every 2 steps to avoid excessive re-renders
3. THE Dashboard SHALL support a configurable auto-step interval between 200ms and 2000ms via a speed slider

### Requirement 13: Multi-Agent View (Stretch)

**User Story:** As a judge, I want to see the state and last action of each agent, so that I can understand how the three agents collaborate.

#### Acceptance Criteria

1. WHERE the AgentPanel feature is enabled, THE AgentPanel SHALL display one card per agent (ScenarioArchitect, ResponseCoordinator, OversightJudge)
2. WHERE the AgentPanel feature is enabled, WHEN an agent acts, THE AgentPanel SHALL update that agent's card with the latest action and status indicator (idle/thinking/acted)

### Requirement 14: Learning Visualization (Stretch)

**User Story:** As a judge, I want to see how the RLAIF learning loop works, so that I can understand the self-improvement mechanism.

#### Acceptance Criteria

1. WHERE the LearningPanel feature is enabled, THE LearningPanel SHALL display a flow diagram showing: Bad Action → Judge Correction → Buffer → Training → Improved Decision
2. WHERE the LearningPanel feature is enabled, THE LearningPanel SHALL show the current buffer size, last correction details, and training status

### Requirement 15: Scenario Builder (Stretch)

**User Story:** As a judge, I want to build custom scenarios with pre-configured incidents and events, so that I can test specific agent behaviors.

#### Acceptance Criteria

1. WHERE the ScenarioBuilder feature is enabled, THE ControlPanel SHALL provide a scenario builder interface for queuing multiple incidents and events before starting a simulation
2. WHERE the ScenarioBuilder feature is enabled, WHEN a scenario is started, THE SimulationStore SHALL inject the queued events at their configured time steps

### Requirement 16: Manual vs AI Toggle (Stretch)

**User Story:** As a judge, I want to switch between AI-controlled and manual modes, so that I can compare agent decisions with my own.

#### Acceptance Criteria

1. WHERE the ManualMode feature is enabled, THE ControlPanel SHALL provide a toggle to switch between "ai" and "manual" modes
2. WHERE the ManualMode feature is enabled, WHILE the mode is "manual", THE ControlPanel SHALL display action selection controls (action type, target intersection, parameters) for the judge to submit actions directly
3. WHERE the ManualMode feature is enabled, WHILE the mode is "ai", THE SimulationStore SHALL auto-step using the backend's AI agent decisions
