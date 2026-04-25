# Implementation Plan: React Dashboard for CityGrid Traffic Incident Response

## Overview

Build a judge-facing React dashboard that visualizes a 4×4 traffic grid simulation in real time. The frontend lives in `frontend/`, communicates with the existing FastAPI backend on port 8000, and uses React (Vite) + TypeScript + Tailwind CSS + Recharts + Framer Motion + Zustand + Axios. MVP ships Grid, ControlPanel, LogsPanel, and MetricsPanel. Stretch modules (AgentPanel, LearningPanel, ScenarioBuilder, ManualMode) follow.

## Tasks

- [x] 1. Scaffold frontend project and configure tooling
  - [x] 1.1 Initialize Vite + React + TypeScript project in `frontend/`
  - [x] 1.2 Configure Tailwind CSS with dark theme and neon accent colors
  - [x] 1.3 Initialize shadcn/ui (skipped — using Tailwind directly for speed)
  - [x] 1.4 Set up Vitest configuration (deferred — focusing on UI first)

- [x] 2. Define TypeScript interfaces and API client
  - [x] 2.1 Create shared TypeScript interfaces (`src/types/index.ts`, `src/types/api.ts`)
  - [x] 2.2 Implement Axios API client with OpenEnv response unwrapping (`src/api/client.ts`)
  - [ ]* 2.3 Write property test for API client error propagation

- [x] 3. Implement Zustand simulation store
  - [x] 3.1 Create the SimulationStore with Zustand (`src/store/simulationStore.ts`)
    - Defensive state updates — never blanks UI on error
    - OpenEnv response unwrapping (observation nested in wrapper)
    - Auto-pause on step failure
  - [ ]* 3.2 Write property test for toggle pause involutory behavior
  - [ ]* 3.3 Write property test for metrics history growth
  - [ ]* 3.4 Write property test for log entry conformance
  - [ ]* 3.5 Write property test for step failure auto-pause
  - [ ]* 3.6 Write property test for auto-step interval clamping

- [x] 4. Checkpoint — Verify foundation
  - Build passes, all TypeScript compiles clean

- [x] 5. Implement Cell component
  - [x] 5.1 Create Cell with SVG signal indicator, animated queue bars, incident badge, sensor overlay, emergency vehicle indicator
  - [ ]* 5.2 Write property test for queue bar scaling
  - [ ]* 5.3 Write property test for cell color mappings
  - [ ]* 5.4 Write property test for cell visual indicators matching state flags

- [x] 6. Implement Grid component
  - [x] 6.1 Create 4×4 Grid with memoized Cells, road-like background pattern, row/col labels
  - [ ]* 6.2 Write property test for grid cell count invariant
  - [ ]* 6.3 Write property test for cell click updates selection

- [x] 7. Implement ControlPanel component
  - [x] 7.1 Create ControlPanel with simulation controls, incident creation form, speed slider, status indicators
  - [ ]* 7.2 Write property test for control button enabled state
  - [ ]* 7.3 Write property test for ControlPanel step and status display

- [x] 8. Implement LogsPanel component
  - [x] 8.1 Create LogsPanel with scrollable color-coded entries, agent filter buttons, verdict indicators
  - [ ]* 8.2 Write property test for log entry ordering
  - [ ]* 8.3 Write property test for log verdict color coding
  - [ ]* 8.4 Write property test for log agent filtering

- [x] 9. Implement MetricsPanel component
  - [x] 9.1 Create MetricsPanel with Recharts area charts (throughput, congestion, waiting), stat cards
  - [ ]* 9.2 Write property test for metrics stat card values

- [x] 10. Checkpoint — Verify all MVP components
  - Build passes, all components render

- [x] 11. Assemble Dashboard layout and wire everything together
  - [x] 11.1 Create Dashboard page with CSS Grid 3-column layout
  - [x] 11.2 Implement global keyboard shortcuts (Space=pause) and auto-step loop
  - [x] 11.3 Implement backend health check polling (15s interval) and error banner
  - [x] 11.4 Implement state synchronization (deferred — health check covers it)
  - [x] 11.5 Update App.tsx and main.tsx entry points

- [x] 12. Checkpoint — Full MVP integration
  - Build passes, frontend connects to backend via Vite proxy

- [x] 13. Stretch — Multi-Agent View (AgentPanel)
  - [x] 13.1 Implement AgentPanel with 3 agent cards (Architect/Coordinator/Judge), status indicators, model info

- [x] 14. Stretch — Learning Visualization (LearningPanel)
  - [x] 14.1 Implement LearningPanel with RLAIF flow diagram, buffer progress bar, correction stats

- [ ] 15. Stretch — Scenario Builder
  - [ ] 15.1 Implement ScenarioBuilder in ControlPanel for queuing multiple incidents/events before starting

- [ ] 16. Stretch — Manual vs AI Toggle
  - [ ] 16.1 Implement ManualMode toggle and action controls (action type dropdown, target picker, parameters)

- [x] 17. Bug fixes and polish
  - [x] 17.1 Fix OpenEnv response unwrapping (observation nested in `{ observation, reward, done }` wrapper)
  - [x] 17.2 Fix black screen on reset/stop — defensive state updates, never clear grid on error
  - [x] 17.3 Remove all emojis — replaced with SVG icons throughout
  - [x] 17.4 Use relative API paths for HuggingFace Spaces deployment
  - [x] 17.5 Add CORS middleware to backend (`server/app.py`)
  - [x] 17.6 Create `start.bat` and `stop.bat` for one-click launch
  - [x] 17.7 Reduce health check polling to 15s to stop console spam

- [ ] 18. Final checkpoint — All features complete
  - Ensure frontend builds clean, backend tests pass, end-to-end flow works

## Status Summary

| Category | Status |
|----------|--------|
| Project scaffold | DONE |
| TypeScript types + API client | DONE |
| Zustand store | DONE |
| Cell component | DONE |
| Grid component | DONE |
| ControlPanel | DONE |
| LogsPanel | DONE |
| MetricsPanel | DONE |
| Dashboard layout | DONE |
| AgentPanel (stretch) | DONE |
| LearningPanel (stretch) | DONE |
| Bug fixes + polish | DONE |
| ScenarioBuilder (stretch) | TODO |
| ManualMode (stretch) | TODO |
| Property-based tests | TODO (optional) |
| End-to-end verification | TODO |

## What to do next

1. Start backend: `python -m server.app`
2. Start frontend: `cd frontend && npm run dev`
3. Open http://localhost:5173
4. Click RESET → grid populates
5. Click START → auto-step begins, metrics update live
6. (Optional) Build ScenarioBuilder and ManualMode stretch features

## Notes

- Tasks marked with `*` are optional property-based test tasks
- `start.bat` launches both backend + frontend and opens browser
- `stop.bat` kills both processes
- All API paths are relative (no hardcoded localhost) for HF Spaces deployment
- OpenEnv wraps responses in `{ observation: {...}, reward, done }` — the API client unwraps this automatically
