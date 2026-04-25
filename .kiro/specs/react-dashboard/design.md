# Design Document: React Dashboard for CityGrid Traffic Incident Response

## Overview

The React Dashboard is a judge-facing demo tool for the CityGrid Traffic Incident Response hackathon project. It provides a real-time visual interface to a 4×4 traffic intersection grid simulation powered by a FastAPI + OpenEnv backend. Judges can observe multi-agent decision-making (ScenarioArchitect, ResponseCoordinator, OversightJudge), trigger incidents and events, view live metrics, and toggle between AI-controlled and manual modes.

The frontend is a single-page application built with React (Vite) + TypeScript, styled with Tailwind CSS and shadcn/ui, using a dark theme with neon accent colors (green, red, yellow). State management is handled by Zustand, API communication by Axios, charts by Recharts, and animations by Framer Motion. The app lives in `frontend/` at the project root and communicates with the existing backend on port 8000.

The minimum viable product (MVP) includes four modules: Grid Visualization, Control Panel, Agent Logs, and Metrics Dashboard. Four additional modules (Multi-Agent View, Learning Visualization, Scenario Builder, Manual vs AI Toggle) are stretch goals.

## Architecture

```mermaid
graph TD
    subgraph Frontend["frontend/ (React + Vite + TypeScript)"]
        Dashboard["Dashboard.tsx (Page)"]
        Store["useSimulationStore (Zustand)"]
        API["api/client.ts (Axios)"]

        Dashboard --> Grid["Grid.tsx"]
        Dashboard --> ControlPanel["ControlPanel.tsx"]
        Dashboard --> LogsPanel["LogsPanel.tsx"]
        Dashboard --> MetricsPanel["MetricsPanel.tsx"]
        Dashboard --> AgentPanel["AgentPanel.tsx"]
        Dashboard --> LearningPanel["LearningPanel.tsx"]

        Grid --> Cell["Cell.tsx"]

        Grid --> Store
        ControlPanel --> Store
        LogsPanel --> Store
        MetricsPanel --> Store
        AgentPanel --> Store
        LearningPanel --> Store

        Store --> API
    end

    subgraph Backend["Existing Backend (FastAPI, port 8000)"]
        Reset["POST /reset"]
        Step["POST /step"]
        State["GET /state"]
        Health["GET /health"]
    end

    API -->|HTTP| Reset
    API -->|HTTP| Step
    API -->|HTTP| State
    API -->|HTTP| Health
```

### Data Flow

```mermaid
sequenceDiagram
    participant User as Judge (User)
    participant UI as Dashboard UI
    participant Store as Zustand Store
    participant API as Axios Client
    participant BE as Backend (port 8000)

    User->>UI: Click "Start Simulation"
    UI->>Store: dispatch startSimulation()
    Store->>API: POST /reset {seed, task_name}
    API->>BE: HTTP POST /reset
    BE-->>API: TrafficObservation (initial state)
    API-->>Store: Update state
    Store-->>UI: Re-render all panels

    loop Simulation Loop (auto-step or manual)
        Store->>API: POST /step {action}
        API->>BE: HTTP POST /step
        BE-->>API: TrafficObservation (new state)
        API-->>Store: Update grid, incidents, metrics, logs
        Store-->>UI: Re-render Grid, Metrics, Logs
    end

    User->>UI: Click cell on grid
    UI->>Store: setSelectedCell(row, col)
    Store-->>UI: Show cell detail overlay

    User->>UI: Create incident via ControlPanel
    UI->>Store: dispatch injectIncident(type, severity, location)
    Store->>API: POST /step {action: inject event}
    API->>BE: HTTP POST /step
    BE-->>API: Updated observation
    API-->>Store: Update state
    Store-->>UI: Re-render
```

## Components and Interfaces

### Component 1: Dashboard (Page)

**Purpose**: Top-level layout container. Arranges all panels in a responsive grid: left sidebar (ControlPanel), center (Grid + Metrics), right sidebar (LogsPanel + AgentPanel).

**Interface**:
```typescript
// pages/Dashboard.tsx
const Dashboard: React.FC = () => {
  // Reads simulation status from store to conditionally render panels
  // Layout: CSS Grid with 3 columns [280px, 1fr, 320px]
}
```

**Responsibilities**:
- Compose all child panels into a cohesive layout
- Initialize the simulation store on mount
- Handle global keyboard shortcuts (e.g., Space = pause/resume)

---

### Component 2: Grid (Main Visualization)

**Purpose**: Renders the 4×4 intersection grid. Each cell represents one intersection with signal state, queue lengths, incident indicators, and sensor status.

**Interface**:
```typescript
// components/Grid.tsx
interface GridProps {
  gridState: IntersectionState[][];   // 4×4 matrix from backend
  selectedCell: [number, number] | null;
  onCellClick: (row: number, col: number) => void;
  onCellHover: (row: number, col: number) => void;
}

const Grid: React.FC<GridProps> = ({ gridState, selectedCell, onCellClick, onCellHover }) => {
  // Renders a 4×4 CSS grid of <Cell /> components
}
```

**Responsibilities**:
- Render 16 Cell components in a 4×4 grid layout
- Pass per-cell state and selection status to each Cell
- Delegate click/hover events upward

---

### Component 3: Cell (Single Intersection)

**Purpose**: Visual representation of one intersection. Shows signal phase (color), queue bars (NS/EW), incident badge, and sensor status.

**Interface**:
```typescript
// components/Cell.tsx
interface CellProps {
  intersection: IntersectionState;
  isSelected: boolean;
  incidents: Incident[];          // Active incidents at this cell
  emergencyVehicles: EmergencyVehicle[];  // Vehicles en route to this cell
  onClick: () => void;
  onHover: () => void;
}

const Cell: React.FC<CellProps> = ({ intersection, isSelected, incidents, emergencyVehicles, onClick, onHover }) => {
  // Signal indicator: colored circle (green/red/yellow)
  // Queue bars: two horizontal bars (NS, EW) with fill proportional to queue/capacity
  // Incident badge: pulsing icon if has_active_incident
  // Sensor offline: blur/opacity overlay if !sensor_online
}
```

**Responsibilities**:
- Display signal phase as a colored indicator (green = NS_GREEN, red = ALL_RED, yellow = EW_GREEN)
- Render queue length bars scaled to QUEUE_CAPACITY (20)
- Show incident severity badge with color coding (minor=yellow, major=orange, critical=red)
- Apply blur/dimming effect when sensor is offline
- Animate state transitions with Framer Motion

---

### Component 4: ControlPanel (Left Sidebar)

**Purpose**: Provides judge controls for creating incidents, triggering events, and managing simulation flow.

**Interface**:
```typescript
// components/ControlPanel.tsx
interface ControlPanelProps {
  simulationStatus: "idle" | "running" | "paused";
  currentStep: number;
  maxSteps: number;
  onReset: (seed: number, taskName: string) => void;
  onStep: () => void;
  onTogglePause: () => void;
  onCreateIncident: (type: IncidentType, severity: IncidentSeverity, location: [number, number]) => void;
  onToggleRushHour: (enabled: boolean) => void;
  onTriggerSensorFailure: (locations: [number, number][]) => void;
}
```

**Responsibilities**:
- Simulation controls: Start, Pause/Resume, Reset, Single Step buttons
- Incident creation form: type dropdown (accident/breakdown/road_work), severity dropdown (minor/major/critical), location picker (grid coordinate selector)
- Event triggers: rush hour toggle, sensor failure button, violation injection
- Display current step count and simulation status

---

### Component 5: LogsPanel (Right Sidebar — Agent Action Stream)

**Purpose**: Scrollable, color-coded log of agent actions and judge evaluations per step.

**Interface**:
```typescript
// components/LogsPanel.tsx
interface LogEntry {
  step: number;
  agent: "Architect" | "Coordinator" | "Judge";
  action: string;
  verdict?: "good" | "bad" | "skip";
  confidence?: number;
  timestamp: number;
}

interface LogsPanelProps {
  logs: LogEntry[];
  maxVisible?: number;  // Default 100, virtualized scroll
}
```

**Responsibilities**:
- Auto-scroll to latest entry
- Color-code entries: green border for verdict=good, red for verdict=bad, neutral for skip
- Highlight correction entries (when Judge overrides Coordinator)
- Support filtering by agent type

---

### Component 6: MetricsPanel (Center Bottom)

**Purpose**: Live charts and stat cards showing simulation performance metrics.

**Interface**:
```typescript
// components/MetricsPanel.tsx
interface MetricsPanelProps {
  metricsHistory: GlobalMetrics[];  // Array of metrics snapshots per step
  currentMetrics: GlobalMetrics;
  currentStep: number;
  totalReward: number;
  activeIncidents: number;
}
```

**Responsibilities**:
- Line charts (Recharts): cumulative score over time, total throughput over time, congestion ratio over time
- Stat cards: current step, total reward, active incidents count, avg wait time, collisions
- Update on every step with smooth transitions

---

### Component 7: AgentPanel (Multi-Agent View)

**Purpose**: Cards showing the current state and last action of each of the three agents.

**Interface**:
```typescript
// components/AgentPanel.tsx
interface AgentState {
  id: "architect" | "coordinator" | "judge";
  name: string;
  lastAction: string;
  details: Record<string, unknown>;  // Agent-specific fields
  status: "idle" | "thinking" | "acted";
}

interface AgentPanelProps {
  agents: AgentState[];
}
```

**Responsibilities**:
- ScenarioArchitect card: difficulty level, current scenario name, description
- ResponseCoordinator card: last decision, reasoning summary, coalition status
- OversightJudge card: last verdict, confidence score, correction (if any)
- Visual status indicator per agent (idle/thinking/acted)

---

### Component 8: LearningPanel (RLAIF Visualization)

**Purpose**: Visualizes the RLAIF learning loop — shows how bad actions get corrected and fed into training.

**Interface**:
```typescript
// components/LearningPanel.tsx
interface LearningState {
  bufferSize: number;
  lastCorrection: { step: number; original: string; corrected: string } | null;
  trainingStatus: "idle" | "collecting" | "training";
  totalCorrections: number;
}

interface LearningPanelProps {
  learningState: LearningState;
}
```

**Responsibilities**:
- Flow diagram: Bad Action → Judge Correction → Buffer → Training → Improved Decision
- Buffer size indicator (progress bar)
- Last correction display
- Training status badge

## Data Models

### Model 1: IntersectionState

```typescript
interface IntersectionState {
  row: number;                    // 0-3
  col: number;                    // 0-3
  signal_phase: "NS_GREEN" | "EW_GREEN" | "ALL_RED" | "ALL_GREEN";
  signal_cooldown: number;        // Ticks until signal can change
  green_duration: number;         // Current green phase length
  ns_queue_length: number;        // Vehicles waiting N-S (-1 if sensor offline)
  ew_queue_length: number;        // Vehicles waiting E-W (-1 if sensor offline)
  vehicles_passed_this_tick: number;
  is_blocked: boolean;            // Blocked by incident
  has_active_incident: boolean;
  sensor_online: boolean;
}
```

**Validation Rules**:
- `row` and `col` must be in range [0, 3]
- Queue lengths are in range [-1, 20] where -1 indicates sensor offline
- `signal_phase` must be one of the four valid phases

### Model 2: Incident

```typescript
interface Incident {
  incident_id: string;            // e.g., "INC-001"
  incident_type: "accident" | "breakdown" | "road_work";
  severity: "minor" | "major" | "critical";
  location: [number, number];     // [row, col]
  started_at: number;             // Step when incident began
  lanes_blocked: number;          // 1-4
  emergency_dispatched: boolean;
  emergency_eta: number;          // -1 if not dispatched
  resolved: boolean;
  escalation_level: number;       // 0-3
}
```

**Validation Rules**:
- `location` coordinates must be in range [0, 3]
- `escalation_level` in range [0, 3]
- `lanes_blocked` in range [1, 4]

### Model 3: GlobalMetrics

```typescript
interface GlobalMetrics {
  total_throughput: number;
  avg_wait_time: number;
  total_waiting_vehicles: number;
  max_queue_length: number;
  active_incidents_count: number;
  incidents_resolved: number;
  violations_detected: number;
  violations_missed: number;
  false_flags: number;
  collisions: number;
  emergency_response_time_avg: number;
  congestion_ratio: number;       // 0.0-1.0
  green_wave_score: number;       // 0.0-1.0
}
```

### Model 4: SimulationStore (Zustand)

```typescript
interface SimulationStore {
  // State
  status: "idle" | "running" | "paused";
  mode: "ai" | "manual";
  step: number;
  maxSteps: number;
  episodeId: string;
  score: number;
  totalReward: number;
  taskName: string;

  // Grid data (from backend observation)
  gridState: IntersectionState[][];
  activeIncidents: Incident[];
  pendingViolations: Violation[];
  emergencyVehicles: EmergencyVehicle[];
  activeReroutes: RerouteInfo[];
  globalMetrics: GlobalMetrics;
  metricsHistory: GlobalMetrics[];

  // UI state
  selectedCell: [number, number] | null;
  logs: LogEntry[];
  agentStates: AgentState[];
  learningState: LearningState;

  // Actions
  reset: (seed: number, taskName: string) => Promise<void>;
  stepSimulation: (action?: TrafficAction) => Promise<void>;
  togglePause: () => void;
  setSelectedCell: (cell: [number, number] | null) => void;
  setMode: (mode: "ai" | "manual") => void;
  addLog: (entry: LogEntry) => void;
  updateAgentState: (agentId: string, state: Partial<AgentState>) => void;
}
```

### Model 5: API Request/Response Types

```typescript
// POST /reset request
interface ResetRequest {
  seed?: number;
  task_name?: string;
}

// POST /step request
interface StepRequest {
  action: {
    action_type: "change_signal" | "adjust_timing" | "dispatch_emergency"
      | "reroute_traffic" | "flag_violation" | "clear_incident" | "noop";
    target_intersection?: [number, number];
    parameters?: Record<string, unknown>;
  };
}

// GET /state response
interface StateResponse {
  episode_id: string;
  step_count: number;
  score: number;
  task_name: string;
  max_steps: number;
}

// Observation (returned by POST /reset and POST /step)
interface TrafficObservation {
  done: boolean;
  reward: number;
  time_step: number;
  task_name: string;
  grid_state: IntersectionState[][];
  active_incidents: Incident[];
  pending_violations: Violation[];
  emergency_vehicles: EmergencyVehicle[];
  active_reroutes: RerouteInfo[];
  global_metrics: GlobalMetrics;
  message: string;
  available_actions: string[];
}
```

## Error Handling

### Error Scenario 1: Backend Unreachable

**Condition**: Backend on port 8000 is not running or network error occurs
**Response**: Display a persistent banner at the top of the dashboard: "Backend unavailable — check that the server is running on port 8000". Disable all control buttons. Retry health check every 5 seconds.
**Recovery**: Auto-dismiss banner and re-enable controls when GET /health succeeds.

### Error Scenario 2: Step Request Fails Mid-Simulation

**Condition**: POST /step returns a 4xx/5xx error during an active simulation
**Response**: Pause the simulation automatically. Show error toast with the response message. Log the error in the LogsPanel as a system entry.
**Recovery**: User can retry the step or reset the simulation.

### Error Scenario 3: Invalid Action in Manual Mode

**Condition**: User submits an action with invalid coordinates or parameters
**Response**: Client-side validation prevents submission. If backend rejects it, display the backend's error message in a toast and in the logs.
**Recovery**: User corrects the input and resubmits.

### Error Scenario 4: Stale State

**Condition**: Frontend state drifts from backend (e.g., after a network hiccup)
**Response**: Periodic GET /state polling (every 10 seconds when idle) to reconcile. If step_count mismatch detected, show warning and offer "Sync State" button.
**Recovery**: Sync button calls GET /state and re-fetches full observation.

## Testing Strategy

### Unit Testing Approach

- **Framework**: Vitest (ships with Vite)
- **Component tests**: React Testing Library for rendering and interaction tests on each component
- **Store tests**: Test Zustand store actions in isolation with mocked API responses
- **Key test cases**:
  - Cell renders correct signal color for each phase
  - Cell shows blur overlay when sensor_online is false
  - ControlPanel disables buttons when status is "idle"
  - LogsPanel auto-scrolls on new entry
  - MetricsPanel renders charts with correct data points
  - Store correctly updates gridState from observation response

### Property-Based Testing Approach

**Property Test Library**: fast-check

- **Grid rendering invariant**: For any valid 4×4 grid state, exactly 16 Cell components are rendered
- **Queue bar scaling**: For any queue length in [0, 20], the bar width is proportional (width = queue / QUEUE_CAPACITY * 100%)
- **Log ordering**: Logs are always displayed in ascending step order
- **Metrics history**: metricsHistory length equals the number of completed steps

### Integration Testing Approach

- **API integration**: Mock Service Worker (MSW) to intercept Axios calls and return fixture observations
- **Full flow test**: Reset → Step × N → verify grid updates, metrics accumulate, logs populate
- **Error flow test**: Simulate backend down → verify banner appears → restore → verify recovery

## Performance Considerations

- **Virtualized log list**: Use `react-window` or similar for the LogsPanel when logs exceed 200 entries to avoid DOM bloat
- **Memoization**: Wrap Cell components in `React.memo` since only cells with changed state need re-rendering (most cells stay static per step)
- **Chart throttling**: Recharts re-renders on every data change; throttle metricsHistory updates to batch every 2 steps if auto-stepping faster than 500ms
- **Auto-step interval**: Default 1 second between steps in AI mode; configurable via a speed slider (200ms–2000ms)
- **Bundle size**: Use shadcn/ui's copy-paste component model (no full library import) to keep bundle lean

## Security Considerations

- **CORS**: Backend must allow requests from the Vite dev server origin (typically `http://localhost:5173`). Add CORS middleware to FastAPI if not already present.
- **No authentication**: This is a hackathon demo tool, not a production system. No auth layer needed.
- **Input sanitization**: All user inputs in ControlPanel (incident type, severity, coordinates) are constrained to dropdown/select values — no free-text injection vectors.
- **API proxy**: In production, Vite's proxy config routes `/api` to the backend to avoid CORS issues entirely.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Grid cell count invariant

*For any* valid 4×4 IntersectionState matrix provided to the Grid component, exactly 16 Cell components SHALL be rendered.

**Validates: Requirement 1.1**

### Property 2: Cell click updates selection

*For any* Cell at coordinates (row, col) in the Grid, clicking that Cell SHALL set the SimulationStore's selectedCell to [row, col].

**Validates: Requirement 1.3**

### Property 3: Cell color mappings

*For any* IntersectionState with a valid signal_phase, the Cell's signal indicator color SHALL match the defined mapping (NS_GREEN→green, ALL_RED→red, EW_GREEN→yellow, ALL_GREEN→distinct). Additionally, *for any* Incident with a valid severity, the Cell's incident badge color SHALL match the severity mapping (minor→yellow, major→orange, critical→red).

**Validates: Requirements 2.1, 2.4**

### Property 4: Queue bar scaling

*For any* queue_length value in the range [0, 20], the Cell's queue bar width SHALL equal (queue_length / QUEUE_CAPACITY) × 100%.

**Validates: Requirement 2.2**

### Property 5: Cell visual indicators match state flags

*For any* IntersectionState, the Cell SHALL display a pulsing incident badge if and only if has_active_incident is true, and SHALL display a blur/dimming overlay if and only if sensor_online is false.

**Validates: Requirements 2.3, 2.5**

### Property 6: Control button enabled state matches simulation status

*For any* SimulationStore state, the ControlPanel's Pause/Resume and Single Step buttons SHALL be disabled when status is "idle" and enabled when status is "running" or "paused".

**Validates: Requirements 3.2, 3.3**

### Property 7: ControlPanel displays correct step and status

*For any* SimulationStore state with a step count and status value, the ControlPanel SHALL display text matching that step count and status.

**Validates: Requirement 3.9**

### Property 8: Log entries display in step order

*For any* sequence of LogEntry objects added to the SimulationStore, the LogsPanel SHALL display them in ascending step order.

**Validates: Requirement 4.1**

### Property 9: Log verdict color coding

*For any* LogEntry with a verdict value, the LogsPanel SHALL render a green border for "good", red border for "bad", and neutral border for "skip".

**Validates: Requirement 4.2**

### Property 10: Log agent filtering

*For any* set of LogEntry objects and any selected agent filter (Architect, Coordinator, or Judge), the LogsPanel SHALL display only entries whose agent field matches the filter.

**Validates: Requirement 4.4**

### Property 11: Metrics stat cards display correct values

*For any* GlobalMetrics object, the MetricsPanel stat cards SHALL display values matching the current step, total reward, active incidents count, average wait time, and collisions from that object.

**Validates: Requirement 5.3**

### Property 12: Metrics history grows monotonically with steps

*For any* sequence of N successful stepSimulation calls, the SimulationStore's metricsHistory array SHALL have length N, with each entry corresponding to the GlobalMetrics from that step's Observation response.

**Validates: Requirements 5.2, 6.3**

### Property 13: Log entries conform to LogEntry interface

*For any* entry in the SimulationStore's logs array, that entry SHALL have all required LogEntry fields: step (number), agent (string), action (string), and timestamp (number).

**Validates: Requirement 6.4**

### Property 14: Toggle pause is involutory

*For any* SimulationStore with status "running", calling togglePause SHALL set status to "paused". *For any* SimulationStore with status "paused", calling togglePause SHALL set status to "running". Calling togglePause twice SHALL return to the original status.

**Validates: Requirement 6.5**

### Property 15: API client error propagation

*For any* HTTP error status code in the range [400, 599] returned by the Backend, the API Client SHALL throw an error containing both the status code and the response message.

**Validates: Requirement 7.3**

### Property 16: Step failure auto-pauses simulation

*For any* error response from POST /step while the SimulationStore status is "running", the store SHALL automatically set status to "paused".

**Validates: Requirement 9.1**

### Property 17: Auto-step interval clamping

*For any* value set on the speed slider, the resulting auto-step interval SHALL be clamped to the range [200ms, 2000ms].

**Validates: Requirement 12.3**

## Dependencies

| Package | Purpose | Version |
|---------|---------|---------|
| react | UI framework | ^18.x |
| react-dom | DOM rendering | ^18.x |
| typescript | Type safety | ^5.x |
| vite | Build tool / dev server | ^5.x |
| tailwindcss | Utility-first CSS | ^3.x |
| shadcn/ui | Component library (copy-paste) | latest |
| recharts | Charts and graphs | ^2.x |
| framer-motion | Animations | ^11.x |
| zustand | State management | ^4.x |
| axios | HTTP client | ^1.x |
| @tanstack/react-query | Server state / caching (optional) | ^5.x |
| vitest | Unit testing | ^1.x |
| @testing-library/react | Component testing | ^14.x |
| fast-check | Property-based testing | ^3.x |
| msw | API mocking for tests | ^2.x |
| clsx / tailwind-merge | Conditional class merging | latest |
