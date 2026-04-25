import type {
  IntersectionState,
  Incident,
  Violation,
  EmergencyVehicle,
  RerouteInfo,
  GlobalMetrics,
} from './index';

// ── Request Types ───────────────────────────────────────────
export interface ResetRequest {
  seed?: number;
  task_name?: string;
}

export interface StepRequest {
  action: {
    action_type: string;
    target_intersection?: [number, number];
    parameters?: Record<string, unknown>;
  };
}

// ── Response Types ──────────────────────────────────────────
export interface StateResponse {
  episode_id: string;
  step_count: number;
  score: number;
  task_name: string;
  max_steps: number;
}

// The raw observation fields from the backend
export interface TrafficObservation {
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

// OpenEnv HTTP server wraps observation in { observation, reward, done }
export interface OpenEnvResponse {
  observation: Record<string, unknown>;
  reward: number;
  done: boolean;
}
