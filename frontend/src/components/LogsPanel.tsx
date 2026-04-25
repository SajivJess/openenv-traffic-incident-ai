import { useEffect, useRef, useState } from 'react';
import { useSimulationStore } from '../store/simulationStore';
import type { AgentName } from '../types';

const VERDICT_STYLES = {
  good: 'border-l-2 border-l-neon-green/60 bg-neon-green/[0.03]',
  bad: 'border-l-2 border-l-neon-red/60 bg-neon-red/[0.03]',
  skip: 'border-l-2 border-l-gray-700/40 bg-transparent',
} as const;

const AGENT_COLORS: Record<AgentName, string> = {
  Architect: 'text-neon-purple',
  Coordinator: 'text-neon-yellow',
  Judge: 'text-neon-green',
  System: 'text-gray-500',
};

const AGENT_BADGES: Record<AgentName, string> = {
  Architect: 'bg-neon-purple/10 border-neon-purple/20',
  Coordinator: 'bg-neon-yellow/10 border-neon-yellow/20',
  Judge: 'bg-neon-green/10 border-neon-green/20',
  System: 'bg-gray-800/50 border-gray-700/30',
};

export default function LogsPanel() {
  const logs = useSimulationStore((s) => s.logs);
  const [filter, setFilter] = useState<AgentName | 'All'>('All');
  const scrollRef = useRef<HTMLDivElement>(null);

  const filtered = filter === 'All' ? logs : logs.filter((l) => l.agent === filter);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [filtered.length]);

  return (
    <div className="h-full flex flex-col bg-surface-light/20">
      {/* Header */}
      <div className="p-3 border-b border-border">
        <div className="flex items-center justify-between mb-2.5">
          <h2 className="text-xs font-bold text-white tracking-tight">Agent Logs</h2>
          <span className="text-[9px] text-gray-600 font-mono">{logs.length} entries</span>
        </div>
        <div className="flex gap-1">
          {(['All', 'Architect', 'Coordinator', 'Judge', 'System'] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-2 py-1 rounded-md text-[9px] font-mono tracking-wide transition-all duration-200 ${
                filter === f
                  ? 'bg-neon-green/15 text-neon-green border border-neon-green/25'
                  : 'bg-surface text-gray-600 border border-border hover:text-gray-400 hover:border-border-light'
              }`}
            >
              {f === 'All' ? 'ALL' : f.slice(0, 4).toUpperCase()}
            </button>
          ))}
        </div>
      </div>

      {/* Log entries */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-2 space-y-1">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-32 text-gray-600">
            <svg width="24" height="24" viewBox="0 0 24 24" className="mb-2 opacity-30">
              <rect x="3" y="3" width="18" height="18" rx="3" fill="none" stroke="currentColor" strokeWidth="1.5" />
              <line x1="7" y1="9" x2="17" y2="9" stroke="currentColor" strokeWidth="1" opacity="0.5" />
              <line x1="7" y1="13" x2="14" y2="13" stroke="currentColor" strokeWidth="1" opacity="0.5" />
              <line x1="7" y1="17" x2="11" y2="17" stroke="currentColor" strokeWidth="1" opacity="0.5" />
            </svg>
            <span className="text-[10px] font-mono">No logs yet</span>
          </div>
        ) : (
          filtered.map((log, i) => {
            const verdictStyle = log.verdict ? VERDICT_STYLES[log.verdict] : 'border-l-2 border-l-gray-800';
            const agentColor = AGENT_COLORS[log.agent] ?? 'text-gray-400';
            const agentBadge = AGENT_BADGES[log.agent] ?? AGENT_BADGES.System;
            return (
              <div
                key={i}
                className={`${verdictStyle} rounded-r-lg px-2.5 py-1.5 transition-colors hover:bg-white/[0.02]`}
              >
                <div className="flex items-center gap-1.5">
                  <span className="text-[9px] text-gray-600 font-mono w-6">#{log.step}</span>
                  <span className={`text-[9px] font-bold font-mono px-1.5 py-0.5 rounded border ${agentBadge} ${agentColor}`}>
                    {log.agent.slice(0, 4).toUpperCase()}
                  </span>
                  {log.verdict && log.verdict !== 'skip' && (
                    <span className={`text-[8px] font-mono ml-auto ${log.verdict === 'good' ? 'text-neon-green/60' : 'text-neon-red/60'}`}>
                      {log.verdict.toUpperCase()}
                    </span>
                  )}
                  {log.confidence !== undefined && log.confidence > 0 && (
                    <span className="text-[8px] text-gray-600 font-mono">
                      {(log.confidence * 100).toFixed(0)}%
                    </span>
                  )}
                </div>
                <div className="text-[10px] text-gray-400 mt-0.5 break-words leading-relaxed pl-7">{log.action}</div>
              </div>
            );
          })
        )}
      </div>

      {/* Footer */}
      <div className="px-3 py-2 border-t border-border text-[9px] text-gray-600 font-mono flex justify-between">
        <span>{filtered.length} shown</span>
        <span>{logs.length} total</span>
      </div>
    </div>
  );
}
