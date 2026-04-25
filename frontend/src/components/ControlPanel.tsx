import { useState } from 'react';
import { useSimulationStore } from '../store/simulationStore';

function SectionHeader({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-2 mb-2">
      <div className="h-px flex-1 bg-border" />
      <span className="text-[10px] text-gray-500 font-mono tracking-widest uppercase">{children}</span>
      <div className="h-px flex-1 bg-border" />
    </div>
  );
}

function ActionButton({ onClick, disabled, color, children }: {
  onClick: () => void; disabled: boolean; color: string; children: React.ReactNode;
}) {
  const colorMap: Record<string, string> = {
    green: 'bg-neon-green/10 text-neon-green border-neon-green/25 hover:bg-neon-green/20 hover:border-neon-green/40',
    yellow: 'bg-neon-yellow/10 text-neon-yellow border-neon-yellow/25 hover:bg-neon-yellow/20 hover:border-neon-yellow/40',
    cyan: 'bg-neon-cyan/10 text-neon-cyan border-neon-cyan/25 hover:bg-neon-cyan/20 hover:border-neon-cyan/40',
    red: 'bg-neon-red/10 text-neon-red border-neon-red/25 hover:bg-neon-red/20 hover:border-neon-red/40',
  };
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`${colorMap[color]} border rounded-lg px-3 py-2 text-xs font-semibold font-mono tracking-wide transition-all duration-200 disabled:opacity-20 disabled:cursor-not-allowed disabled:hover:bg-transparent`}
    >
      {children}
    </button>
  );
}

export default function ControlPanel() {
  const status = useSimulationStore((s) => s.status);
  const step = useSimulationStore((s) => s.step);
  const maxSteps = useSimulationStore((s) => s.maxSteps);
  const done = useSimulationStore((s) => s.done);
  const backendAvailable = useSimulationStore((s) => s.backendAvailable);
  const autoStepInterval = useSimulationStore((s) => s.autoStepInterval);
  const totalReward = useSimulationStore((s) => s.totalReward);
  const globalMetrics = useSimulationStore((s) => s.globalMetrics);
  const reset = useSimulationStore((s) => s.reset);
  const stepSimulation = useSimulationStore((s) => s.stepSimulation);
  const togglePause = useSimulationStore((s) => s.togglePause);
  const setAutoStepInterval = useSimulationStore((s) => s.setAutoStepInterval);

  const [seed, setSeed] = useState(42);
  const [taskName, setTaskName] = useState('traffic_management');
  const [incType, setIncType] = useState('accident');
  const [incSeverity, setIncSeverity] = useState('minor');
  const [incRow, setIncRow] = useState(0);
  const [incCol, setIncCol] = useState(0);

  const disabled = !backendAvailable;
  const canStep = status !== 'idle' && !done && !disabled;

  const statusColor = status === 'running' ? '#39FF14' : status === 'paused' ? '#FFE600' : '#666';

  return (
    <div className="h-full overflow-y-auto p-4 space-y-5 bg-surface-light/30">
      {/* Header */}
      <div>
        <h2 className="text-base font-bold text-white tracking-tight">Control Panel</h2>
        <div className="flex items-center gap-2 mt-2">
          <div className="status-dot" style={{ backgroundColor: statusColor, boxShadow: `0 0 6px ${statusColor}` }} />
          <span className="text-[11px] font-mono" style={{ color: statusColor }}>{status.toUpperCase()}</span>
          <span className="text-[10px] text-gray-600 font-mono">Step {step}/{maxSteps}</span>
          {done && <span className="text-[10px] text-neon-red font-mono font-bold ml-auto">COMPLETE</span>}
        </div>
      </div>

      {/* Quick Stats */}
      <div className="grid grid-cols-2 gap-2">
        <div className="bg-surface-card rounded-lg p-2 border border-border">
          <div className="text-[9px] text-gray-600 font-mono">REWARD</div>
          <div className="text-sm font-bold text-neon-cyan font-mono">{totalReward.toFixed(3)}</div>
        </div>
        <div className="bg-surface-card rounded-lg p-2 border border-border">
          <div className="text-[9px] text-gray-600 font-mono">THROUGHPUT</div>
          <div className="text-sm font-bold text-neon-green font-mono">{globalMetrics.total_throughput}</div>
        </div>
      </div>

      {/* Simulation Setup */}
      <div>
        <SectionHeader>Simulation</SectionHeader>
        <div className="space-y-2">
          <select
            value={taskName}
            onChange={(e) => setTaskName(e.target.value)}
            className="w-full bg-surface border border-border rounded-lg px-3 py-2 text-xs text-gray-300 font-mono focus:border-neon-green/40 focus:outline-none transition-colors"
          >
            <option value="violation_detection">Easy: Violation Detection</option>
            <option value="traffic_management">Medium: Traffic Management</option>
            <option value="multi_incident_response">Hard: Multi-Incident Response</option>
            <option value="dynamic_scenario">Dynamic: AI Generated</option>
          </select>
          <div className="flex items-center gap-2">
            <label className="text-[10px] text-gray-500 font-mono w-10">SEED</label>
            <input
              type="number"
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value))}
              className="flex-1 bg-surface border border-border rounded-lg px-3 py-1.5 text-xs text-gray-300 font-mono focus:border-neon-green/40 focus:outline-none transition-colors"
            />
          </div>
        </div>
      </div>

      {/* Controls */}
      <div>
        <SectionHeader>Controls</SectionHeader>
        <div className="grid grid-cols-2 gap-2">
          <ActionButton onClick={() => reset(seed, taskName)} disabled={disabled} color="green">
            RESET
          </ActionButton>
          <ActionButton onClick={togglePause} disabled={status === 'idle' || disabled} color="yellow">
            {status === 'running' ? 'PAUSE' : 'START'}
          </ActionButton>
          <ActionButton onClick={() => stepSimulation()} disabled={!canStep} color="cyan">
            STEP
          </ActionButton>
          <ActionButton onClick={() => reset(seed, taskName)} disabled={disabled} color="red">
            STOP
          </ActionButton>
        </div>
      </div>

      {/* Speed */}
      <div>
        <SectionHeader>Speed</SectionHeader>
        <div className="px-1">
          <input
            type="range"
            min={200}
            max={2000}
            step={100}
            value={autoStepInterval}
            onChange={(e) => setAutoStepInterval(Number(e.target.value))}
            className="w-full accent-neon-green h-1"
          />
          <div className="flex justify-between text-[9px] text-gray-600 font-mono mt-1">
            <span>FAST</span>
            <span className="text-neon-green">{autoStepInterval}ms</span>
            <span>SLOW</span>
          </div>
        </div>
      </div>

      {/* Incident Injection */}
      <div>
        <SectionHeader>Inject Incident</SectionHeader>
        <div className="space-y-2">
          <div className="grid grid-cols-2 gap-2">
            <select value={incType} onChange={(e) => setIncType(e.target.value)} className="bg-surface border border-border rounded-lg px-2 py-1.5 text-xs text-gray-300 font-mono focus:border-neon-orange/40 focus:outline-none">
              <option value="accident">Accident</option>
              <option value="breakdown">Breakdown</option>
              <option value="road_work">Road Work</option>
            </select>
            <select value={incSeverity} onChange={(e) => setIncSeverity(e.target.value)} className="bg-surface border border-border rounded-lg px-2 py-1.5 text-xs text-gray-300 font-mono focus:border-neon-orange/40 focus:outline-none">
              <option value="minor">Minor</option>
              <option value="major">Major</option>
              <option value="critical">Critical</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-[9px] text-gray-600 font-mono">ROW</label>
              <select value={incRow} onChange={(e) => setIncRow(Number(e.target.value))} className="w-full bg-surface border border-border rounded-lg px-2 py-1.5 text-xs text-gray-300 font-mono">
                {[0, 1, 2, 3].map((r) => <option key={r} value={r}>{r}</option>)}
              </select>
            </div>
            <div>
              <label className="text-[9px] text-gray-600 font-mono">COL</label>
              <select value={incCol} onChange={(e) => setIncCol(Number(e.target.value))} className="w-full bg-surface border border-border rounded-lg px-2 py-1.5 text-xs text-gray-300 font-mono">
                {[0, 1, 2, 3].map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
          </div>
          <ActionButton
            onClick={() => stepSimulation({
              action_type: 'dispatch_emergency',
              target_intersection: [incRow, incCol],
              parameters: { unit_type: 'ambulance' },
            })}
            disabled={!canStep}
            color="red"
          >
            DISPATCH EMERGENCY
          </ActionButton>
        </div>
      </div>

      {/* Connection Status */}
      <div className="pt-2 border-t border-border">
        <div className="flex items-center gap-2 text-[10px] font-mono">
          <div className={`status-dot ${backendAvailable ? 'status-dot-online' : 'status-dot-offline'}`} />
          <span className={backendAvailable ? 'text-gray-400' : 'text-neon-red/70'}>
            {backendAvailable ? 'Backend Connected' : 'Backend Offline'}
          </span>
        </div>
      </div>
    </div>
  );
}
