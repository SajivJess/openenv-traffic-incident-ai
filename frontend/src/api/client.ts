import axios, { AxiosError } from 'axios';
import type { ResetRequest, StepRequest, StateResponse, TrafficObservation, OpenEnvResponse } from '../types/api';

const api = axios.create({
  baseURL: '',  // Relative paths for HF Spaces compatibility
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
});

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = 'ApiError';
  }
}

function handleError(err: unknown): never {
  if (err instanceof AxiosError) {
    const status = err.response?.status ?? 0;
    const msg = err.response?.data?.detail ?? err.message;
    throw new ApiError(status, `[${status}] ${msg}`);
  }
  throw err;
}

/**
 * Unwrap the OpenEnv response wrapper.
 * OpenEnv wraps responses as { observation: {...}, reward, done }.
 * The observation contains all the TrafficObservation fields.
 */
function unwrapObservation(data: OpenEnvResponse | TrafficObservation): TrafficObservation {
  // Check if it's wrapped (has 'observation' key with nested data)
  if ('observation' in data && data.observation && typeof data.observation === 'object' && 'grid_state' in data.observation) {
    const obs = data.observation as unknown as TrafficObservation;
    // Merge top-level reward/done into the observation
    return {
      ...obs,
      reward: (data as OpenEnvResponse).reward ?? obs.reward ?? 0,
      done: (data as OpenEnvResponse).done ?? obs.done ?? false,
    };
  }
  // Not wrapped — return as-is (direct observation)
  return data as TrafficObservation;
}

export async function resetSimulation(
  seed?: number,
  taskName?: string
): Promise<TrafficObservation> {
  try {
    const body: ResetRequest = {};
    if (seed !== undefined) body.seed = seed;
    if (taskName) body.task_name = taskName;
    const { data } = await api.post('/reset', body);
    return unwrapObservation(data);
  } catch (err) {
    handleError(err);
  }
}

export async function stepSimulation(
  action: StepRequest['action']
): Promise<TrafficObservation> {
  try {
    const { data } = await api.post('/step', { action });
    return unwrapObservation(data);
  } catch (err) {
    handleError(err);
  }
}

export async function getState(): Promise<StateResponse> {
  try {
    const { data } = await api.get<StateResponse>('/state');
    return data;
  } catch (err) {
    handleError(err);
  }
}

export async function healthCheck(): Promise<boolean> {
  try {
    await api.get('/health');
    return true;
  } catch {
    return false;
  }
}
