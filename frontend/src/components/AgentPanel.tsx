import { useSimulationStore } from '../store/simulationStore';

const AGENT_CONFIG = {
  architect: { label: 'SCENARIO ARCHITECT', color: '#BF40FF', model: 'llama-3.3-70b' },
  coordinator: { label: 'RESPONSE COORDINATOR', color: '#FFE600', model: 'llama-3.1-8b' },
  judge: { label: 'OVERSIGHT JUDGE', color: '#39FF14', model: 'llama-3.3-70b' },
} as const;

const STATUS_STYLES = {
  idle: { color: '#666', label: 'IDLE' },
  thinking: { color: '#FFE600', label: 'THINKING...' },
  acted: { color: '#39FF14', label: 'ACTED' },
} as const;

export default function AgentPanel() {
  const agentStates = useSimulationStore((s) => s.agentStates);

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2 px-1">
        <div className="h-px flex-1 bg-border" />
        <span className="text-[9px] text-gray-600 font-mono tracking-widest">AGENTS</span>
        <div className="h-px flex-1 bg-border" />
      </div>

      {agentStates.map((agent) => {
        const config = AGENT_CONFIG[agent.id];
        const statusStyle = STATUS_STYLES[agent.status];

        return (
          <div
            key={agent.id}
            className="bg-surface-card rounded-xl p-2.5 border border-border hover:border-border-light transition-colors"
          >
            {/* Header */}
            <div className="flex items-center justify-between mb-1.5">
              <div className="flex items-center gap-1.5">
                <div className="w-2 h-2 rounded-full" style={{ backgroundColor: config.color, boxShadow: `0 0 6px ${config.color}40` }} />
                <span className="text-[9px] font-mono font-bold tracking-wider" style={{ color: config.color }}>
                  {config.label}
                </span>
              </div>
              <div className="flex items-center gap-1">
                <div className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: statusStyle.color }} />
                <span className="text-[8px] font-mono" style={{ color: statusStyle.color }}>{statusStyle.label}</span>
              </div>
            </div>

            {/* Model */}
            <div className="text-[8px] text-gray-600 font-mono mb-1">
              Model: {config.model}
            </div>

            {/* Last action */}
            {agent.lastAction && (
              <div className="text-[10px] text-gray-400 bg-surface rounded-md px-2 py-1 font-mono break-words">
                {agent.lastAction}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
