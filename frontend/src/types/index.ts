// ── Constants ────────────────────────────────────────────────
export const QUEUE_CAPACITY = 20;
export const GRID_SIZE = 4;

// ── Grid & Intersection ─────────────────────────────────────
export type SignalPhase = "NS_GREEN" | "EW_GREEN" | "ALL_RED" | "ALL_GREEN";

export interface IntersectionState {
  row: number;
  col: number;
  signal_phase: SignalPhase;
  signal_cooldown: number;
  green_duration: number;
  ns_queue_length: number; // -1 = sensor offline
  ew_queue_length: number; // -1 = sensor offline
  vehicles_passed_this_tick: number;
  is_blocked: boolean;
  has_active_incident: boolean;
  sensor_online: boolean;
}

// ── Incidents ───────────────────────────────────────────────
export type IncidentType = "accident" | "breakdown" | "road_work";
export type IncidentSeverity = "minor" | "major" | "critical";

export interface Incident {
  incident_id: string;
  incident_type: IncidentType;
  severity: IncidentSeverity;
  location: [number, number];
  started_at: number;
  lanes_blocked: number;
  emergency_dispatched: boolean;
  emergency_eta: number;
  resolved: boolean;
  escalation_level: number;
}

// ── Violations ──────────────────────────────────────────────
export interface Violation {
  violation_id: string;
  violation_type: string;
  location: [number, number];
  occurred_at: number;
  flagged: boolean;
  expires_at: number;
}

// ── Emergency Vehicles ──────────────────────────────────────
export interface EmergencyVehicle {
  unit_id: string;
  unit_type: string;
  current_location: [number, number];
  destination: [number, number];
  eta: number;
  dispatched_at: number;
}

// ── Reroutes ────────────────────────────────────────────────
export interface RerouteInfo {
  location: [number, number];
  blocked_direction: string;
  active_since: number;
}

// ── Metrics ─────────────────────────────────────────────────
export interface GlobalMetrics {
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
  congestion_ratio: number;
  green_wave_score: number;
}

// ── Logs ────────────────────────────────────────────────────
export type AgentName = "Architect" | "Coordinator" | "Judge" | "System";
export type Verdict = "good" | "bad" | "skip";

export interface LogEntry {
  step: number;
  agent: AgentName;
  action: string;
  verdict?: Verdict;
  confidence?: number;
  timestamp: number;
}

// ── Agent State (for multi-agent view) ──────────────────────
export type AgentStatus = "idle" | "thinking" | "acted";

export interface AgentState {
  id: "architect" | "coordinator" | "judge";
  name: string;
  lastAction: string;
  details: Record<string, unknown>;
  status: AgentStatus;
}

// ── Learning State (for RLAIF panel) ────────────────────────
export type TrainingStatus = "idle" | "collecting" | "training";

export interface LearningState {
  bufferSize: number;
  bufferCapacity: number;
  lastCorrection: { step: number; original: string; corrected: string } | null;
  trainingStatus: TrainingStatus;
  totalCorrections: number;
}

// ── Simulation Status ───────────────────────────────────────
export type SimulationStatus = "idle" | "running" | "paused";
export type SimulationMode = "ai" | "manual";
