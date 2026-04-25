import { create } from 'zustand';
import * as api from '../api/client';
import type {
  IntersectionState,
  Incident,
  Violation,
  EmergencyVehicle,
  RerouteInfo,
  GlobalMetrics,
  LogEntry,
  AgentState,
  LearningState,
  SimulationStatus,
  SimulationMode,
} from '../types';
import type { StepRequest } from '../types/api';

interface SimulationStore {
  // ── State ──────────────────────────────────────────────────
  status: SimulationStatus;
  mode: SimulationMode;
  step: number;
  maxSteps: number;
  episodeId: string;
  score: number;
  totalReward: number;
  taskName: string;

  // Grid data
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
  autoStepInterval: number;
  backendAvailable: boolean;
  message: string;
  done: boolean;

  // ── Actions ────────────────────────────────────────────────
  reset: (seed: number, taskName: string) => Promise<void>;
  stepSimulation: (action?: StepRequest['action']) => Promise<void>;
  togglePause: () => void;
  setSelectedCell: (cell: [number, number] | null) => void;
  setMode: (mode: SimulationMode) => void;
  addLog: (entry: LogEntry) => void;
  setAutoStepInterval: (ms: number) => void;
  setBackendAvailable: (available: boolean) => void;
}

const DEFAULT_METRICS: GlobalMetrics = {
  total_throughput: 0,
  avg_wait_time: 0,
  total_waiting_vehicles: 0,
  max_queue_length: 0,
  active_incidents_count: 0,
  incidents_resolved: 0,
  violations_detected: 0,
  violations_missed: 0,
  false_flags: 0,
  collisions: 0,
  emergency_response_time_avg: 0,
  congestion_ratio: 0,
  green_wave_score: 0,
};

const DEFAULT_LEARNING: LearningState = {
  bufferSize: 0,
  bufferCapacity: 5,
  lastCorrection: null,
  trainingStatus: 'idle',
  totalCorrections: 0,
};

export const useSimulationStore = create<SimulationStore>((set, get) => ({
  // ── Initial State ──────────────────────────────────────────
  status: 'idle',
  mode: 'ai',
  step: 0,
  maxSteps: 40,
  episodeId: '',
  score: 0,
  totalReward: 0,
  taskName: 'traffic_management',
  gridState: [],
  activeIncidents: [],
  pendingViolations: [],
  emergencyVehicles: [],
  activeReroutes: [],
  globalMetrics: DEFAULT_METRICS,
  metricsHistory: [],
  selectedCell: null,
  logs: [],
  agentStates: [
    { id: 'architect', name: 'Scenario Architect', lastAction: '', details: {}, status: 'idle' },
    { id: 'coordinator', name: 'Response Coordinator', lastAction: '', details: {}, status: 'idle' },
    { id: 'judge', name: 'Oversight Judge', lastAction: '', details: {}, status: 'idle' },
  ],
  learningState: DEFAULT_LEARNING,
  autoStepInterval: 1000,
  backendAvailable: false,
  message: '',
  done: false,

  // ── Actions ────────────────────────────────────────────────

  reset: async (seed, taskName) => {
    try {
      const obs = await api.resetSimulation(seed, taskName);

      // Defensive: ensure grid_state is valid before updating
      const gridState = Array.isArray(obs.grid_state) && obs.grid_state.length === 4
        ? obs.grid_state
        : get().gridState;  // Keep existing grid if response is bad

      set({
        status: 'paused',
        step: obs.time_step ?? 0,
        maxSteps: 60,
        taskName: obs.task_name ?? taskName,
        score: 0,
        totalReward: 0,
        gridState,
        activeIncidents: obs.active_incidents ?? [],
        pendingViolations: obs.pending_violations ?? [],
        emergencyVehicles: obs.emergency_vehicles ?? [],
        activeReroutes: obs.active_reroutes ?? [],
        globalMetrics: obs.global_metrics ?? DEFAULT_METRICS,
        metricsHistory: [],
        logs: [{
          step: 0,
          agent: 'System',
          action: `Reset: ${obs.task_name ?? taskName} (seed=${seed})`,
          timestamp: Date.now(),
        }],
        message: obs.message ?? '',
        done: false,
        selectedCell: null,
        backendAvailable: true,
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Reset failed';
      // NEVER blank the screen — only add error log, keep existing UI state
      set((s) => ({
        backendAvailable: false,
        logs: [...s.logs, { step: s.step, agent: 'System', action: `ERROR: ${msg}`, timestamp: Date.now() }],
      }));
    }
  },

  stepSimulation: async (action) => {
    const state = get();
    if (state.done) return;

    const stepAction = action ?? { action_type: 'noop' };

    try {
      const obs = await api.stepSimulation(stepAction);

      // Parse the message for log entries
      const newLogs: LogEntry[] = [{
        step: obs.time_step ?? state.step + 1,
        agent: 'Coordinator',
        action: `${stepAction.action_type}${stepAction.target_intersection ? ` at [${stepAction.target_intersection}]` : ''}`,
        timestamp: Date.now(),
      }];

      set((s) => ({
        step: obs.time_step ?? s.step + 1,
        score: obs.done ? (obs.reward ?? 0) : s.score,
        totalReward: s.totalReward + (obs.reward ?? 0),
        gridState: Array.isArray(obs.grid_state) && obs.grid_state.length === 4 ? obs.grid_state : s.gridState,
        activeIncidents: obs.active_incidents ?? s.activeIncidents,
        pendingViolations: obs.pending_violations ?? s.pendingViolations,
        emergencyVehicles: obs.emergency_vehicles ?? s.emergencyVehicles,
        activeReroutes: obs.active_reroutes ?? s.activeReroutes,
        globalMetrics: obs.global_metrics ?? s.globalMetrics,
        metricsHistory: [...s.metricsHistory, obs.global_metrics ?? s.globalMetrics],
        logs: [...s.logs, ...newLogs],
        message: obs.message ?? '',
        done: obs.done ?? false,
        status: obs.done ? 'idle' : s.status,
      }));
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Step failed';
      set((s) => ({
        status: s.status === 'running' ? 'paused' : s.status,
        logs: [...s.logs, { step: s.step, agent: 'System', action: `ERROR: ${msg}`, timestamp: Date.now() }],
      }));
    }
  },

  togglePause: () => {
    set((s) => ({
      status: s.status === 'running' ? 'paused' : s.status === 'paused' ? 'running' : s.status,
    }));
  },

  setSelectedCell: (cell) => set({ selectedCell: cell }),
  setMode: (mode) => set({ mode }),
  addLog: (entry) => set((s) => ({ logs: [...s.logs, entry] })),
  setAutoStepInterval: (ms) => set({ autoStepInterval: Math.max(200, Math.min(2000, ms)) }),
  setBackendAvailable: (available) => set({ backendAvailable: available }),
}));
