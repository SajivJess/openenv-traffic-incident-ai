import { useEffect, useRef, useCallback } from 'react';
import { useSimulationStore } from '../store/simulationStore';
import { healthCheck } from '../api/client';
import Grid from '../components/Grid';
import ControlPanel from '../components/ControlPanel';
import LogsPanel from '../components/LogsPanel';
import MetricsPanel from '../components/MetricsPanel';
import AgentPanel from '../components/AgentPanel';
import LearningPanel from '../components/LearningPanel';

export default function Dashboard() {
  const status = useSimulationStore((s) => s.status);
  const autoStepInterval = useSimulationStore((s) => s.autoStepInterval);
  const backendAvailable = useSimulationStore((s) => s.backendAvailable);
  const stepSimulation = useSimulationStore((s) => s.stepSimulation);
  const togglePause = useSimulationStore((s) => s.togglePause);
  const setBackendAvailable = useSimulationStore((s) => s.setBackendAvailable);
  const done = useSimulationStore((s) => s.done);

  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Health check polling (every 15s)
  useEffect(() => {
    let mounted = true;
    const check = async () => {
      try {
        const ok = await healthCheck();
        if (mounted) setBackendAvailable(ok);
      } catch {
        if (mounted) setBackendAvailable(false);
      }
    };
    check();
    const id = setInterval(check, 15000);
    return () => { mounted = false; clearInterval(id); };
  }, [setBackendAvailable]);

  // Auto-step loop
  useEffect(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    if (status === 'running' && !done) {
      intervalRef.current = setInterval(() => {
        stepSimulation();
      }, autoStepInterval);
    }
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [status, autoStepInterval, done, stepSimulation]);

  // Keyboard: Space = toggle pause
  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if (e.code === 'Space' && e.target === document.body) {
        e.preventDefault();
        togglePause();
      }
    },
    [togglePause]
  );

  useEffect(() => {
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handleKeyDown]);

  return (
    <div className="h-screen flex flex-col bg-surface text-gray-200 overflow-hidden">
      {/* Backend unavailable banner */}
      {!backendAvailable && (
        <div className="bg-neon-red/8 border-b border-neon-red/20 px-4 py-2 text-center text-xs text-neon-red/80 font-mono tracking-wide">
          <span className="inline-flex items-center gap-2">
            <span className="status-dot status-dot-offline" />
            BACKEND UNAVAILABLE — Run
            <code className="px-1.5 py-0.5 rounded bg-neon-red/10 border border-neon-red/20">start.bat</code>
            or
            <code className="px-1.5 py-0.5 rounded bg-neon-red/10 border border-neon-red/20">python -m server.app</code>
          </span>
        </div>
      )}

      {/* Title bar */}
      <div className="flex items-center justify-between px-5 py-2.5 border-b border-border bg-surface-light/60">
        <div className="flex items-center gap-3">
          <svg width="24" height="24" viewBox="0 0 24 24">
            <rect x="3" y="1" width="18" height="22" rx="4" fill="#0d0d18" stroke="#39FF14" strokeWidth="1" />
            <circle cx="12" cy="6" r="2.5" fill="#FF3131" />
            <circle cx="12" cy="12" r="2.5" fill="#FFE600" />
            <circle cx="12" cy="18" r="2.5" fill="#39FF14" />
          </svg>
          <div>
            <h1 className="text-sm font-bold text-white tracking-tight">CityGrid Traffic AI</h1>
            <span className="text-[9px] text-gray-600 font-mono tracking-wider">MULTI-AGENT SIMULATION DASHBOARD</span>
          </div>
        </div>
        <div className="flex items-center gap-4">
          <div className="text-[10px] text-gray-600 font-mono">
            <kbd className="px-1.5 py-0.5 rounded bg-surface border border-border text-gray-500">SPACE</kbd> pause/resume
          </div>
          <div className="flex items-center gap-1.5">
            <div className={`status-dot ${backendAvailable ? 'status-dot-online' : 'status-dot-offline'}`} />
            <span className="text-[10px] font-mono text-gray-500">{backendAvailable ? 'ONLINE' : 'OFFLINE'}</span>
          </div>
        </div>
      </div>

      {/* Main layout: 3 columns */}
      <div className="flex-1 grid grid-cols-[280px_1fr_340px] overflow-hidden">
        {/* Left sidebar: Control Panel */}
        <div className="border-r border-border overflow-hidden">
          <ControlPanel />
        </div>

        {/* Center: Grid + Metrics */}
        <div className="flex flex-col overflow-hidden">
          <div className="flex-1 overflow-auto">
            <Grid />
          </div>
          <div className="border-t border-border bg-surface-light/30">
            <MetricsPanel />
          </div>
        </div>

        {/* Right sidebar: Logs + Agents + Learning */}
        <div className="border-l border-border overflow-hidden flex flex-col">
          {/* Logs: top half */}
          <div className="flex-1 overflow-hidden min-h-0">
            <LogsPanel />
          </div>

          {/* Agent cards + Learning panel: bottom half */}
          <div className="border-t border-border overflow-y-auto p-3 space-y-3 bg-surface-light/20" style={{ maxHeight: '45%' }}>
            <AgentPanel />
            <LearningPanel />
          </div>
        </div>
      </div>
    </div>
  );
}
