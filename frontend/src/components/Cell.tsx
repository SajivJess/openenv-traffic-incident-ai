import React from 'react';
import { motion } from 'framer-motion';
import type { IntersectionState, Incident, SignalPhase, IncidentSeverity } from '../types';
import { QUEUE_CAPACITY } from '../types';

interface CellProps {
  intersection: IntersectionState;
  isSelected: boolean;
  incidents: Incident[];
  onClick: () => void;
}

const SIGNAL_CONFIG: Record<SignalPhase, { color: string; label: string; glow: string }> = {
  NS_GREEN: { color: '#39FF14', label: 'N-S GO', glow: 'rgba(57,255,20,0.2)' },
  EW_GREEN: { color: '#FFE600', label: 'E-W GO', glow: 'rgba(255,230,0,0.2)' },
  ALL_RED:  { color: '#FF3131', label: 'ALL STOP', glow: 'rgba(255,49,49,0.2)' },
  ALL_GREEN:{ color: '#00FFFF', label: 'DANGER', glow: 'rgba(0,255,255,0.2)' },
};

const SEVERITY_CONFIG: Record<IncidentSeverity, { color: string; bg: string; label: string }> = {
  minor:    { color: '#FFE600', bg: 'rgba(255,230,0,0.12)', label: 'MINOR' },
  major:    { color: '#FF6B00', bg: 'rgba(255,107,0,0.12)', label: 'MAJOR' },
  critical: { color: '#FF3131', bg: 'rgba(255,49,49,0.15)', label: 'CRITICAL' },
};

function QueueBar({ label, value }: { label: string; value: number }) {
  if (value === -1) {
    return (
      <div className="flex items-center gap-1.5">
        <span className="text-[9px] text-gray-600 w-4 font-mono font-bold">{label}</span>
        <div className="flex-1 h-3 rounded-sm bg-surface border border-border-light/30 flex items-center justify-center">
          <div className="flex items-center gap-0.5">
            <div className="w-1 h-1 rounded-full bg-neon-red/40" />
            <span className="text-[7px] text-gray-600 tracking-widest font-mono">NO DATA</span>
          </div>
        </div>
      </div>
    );
  }
  const pct = Math.min((value / QUEUE_CAPACITY) * 100, 100);
  const dynamicColor = pct > 70 ? '#FF3131' : pct > 40 ? '#FFE600' : '#39FF14';
  return (
    <div className="flex items-center gap-1.5">
      <span className="text-[9px] text-gray-500 w-4 font-mono font-bold">{label}</span>
      <div className="flex-1 h-3 rounded-sm bg-surface border border-border-light/30 overflow-hidden relative">
        <motion.div
          className="h-full rounded-sm relative"
          style={{ backgroundColor: dynamicColor, opacity: 0.85 }}
          initial={false}
          animate={{ width: `${pct}%` }}
          transition={{ type: 'spring', stiffness: 200, damping: 25 }}
        />
        {/* Tick marks */}
        <div className="absolute inset-0 flex">
          {[25, 50, 75].map((tick) => (
            <div key={tick} className="absolute h-full w-px bg-white/5" style={{ left: `${tick}%` }} />
          ))}
        </div>
      </div>
      <span className="text-[10px] w-5 text-right font-mono font-bold" style={{ color: dynamicColor }}>{value}</span>
    </div>
  );
}

const Cell = React.memo(function Cell({ intersection, isSelected, incidents, onClick }: CellProps) {
  const { row, col, signal_phase, ns_queue_length, ew_queue_length, has_active_incident, sensor_online, vehicles_passed_this_tick } = intersection;
  const signal = SIGNAL_CONFIG[signal_phase] ?? SIGNAL_CONFIG.ALL_RED;
  const incident = incidents[0];
  const severity = incident ? SEVERITY_CONFIG[incident.severity as IncidentSeverity] : null;

  const totalQueue = (ns_queue_length >= 0 ? ns_queue_length : 0) + (ew_queue_length >= 0 ? ew_queue_length : 0);
  const congestionLevel = totalQueue > 25 ? 'high' : totalQueue > 12 ? 'medium' : 'low';

  return (
    <motion.div
      onClick={onClick}
      className={`
        relative rounded-xl cursor-pointer transition-all overflow-hidden
        ${isSelected ? 'ring-2 ring-neon-cyan/70' : 'ring-1 ring-border'}
        ${congestionLevel === 'high' ? 'bg-neon-red/[0.03]' : 'bg-surface-card'}
      `}
      style={{
        boxShadow: isSelected
          ? '0 0 20px rgba(0,255,255,0.12), inset 0 1px 0 rgba(255,255,255,0.03)'
          : has_active_incident && severity
            ? `0 0 16px ${severity.bg}, inset 0 1px 0 rgba(255,255,255,0.02)`
            : 'inset 0 1px 0 rgba(255,255,255,0.02)',
      }}
      whileHover={{ scale: 1.015, y: -1 }}
      whileTap={{ scale: 0.99 }}
      layout
    >
      {/* Sensor offline overlay */}
      {!sensor_online && (
        <motion.div
          className="absolute inset-0 z-10 flex flex-col items-center justify-center rounded-xl"
          style={{ background: 'rgba(6,6,12,0.75)', backdropFilter: 'blur(2px)' }}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
        >
          <svg width="20" height="20" viewBox="0 0 20 20" className="mb-1">
            <circle cx="10" cy="10" r="8" fill="none" stroke="#FF3131" strokeWidth="1.5" opacity="0.6" />
            <line x1="4" y1="4" x2="16" y2="16" stroke="#FF3131" strokeWidth="1.5" opacity="0.6" />
          </svg>
          <span className="text-[8px] text-neon-red/60 font-mono tracking-wider">SENSOR OFFLINE</span>
        </motion.div>
      )}

      {/* Top bar: coordinates + signal */}
      <div className="flex items-center justify-between px-2.5 pt-2 pb-1">
        <div className="flex items-center gap-1">
          <span className="text-[9px] text-gray-600 font-mono">({row},{col})</span>
          {vehicles_passed_this_tick > 0 && (
            <span className="text-[8px] text-neon-green/50 font-mono">+{vehicles_passed_this_tick}</span>
          )}
        </div>
        {/* Signal indicator */}
        <div className="flex items-center gap-1.5 px-1.5 py-0.5 rounded-md" style={{ background: signal.glow }}>
          <div className="relative">
            <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: signal.color }} />
            <motion.div
              className="absolute inset-0 rounded-full"
              style={{ backgroundColor: signal.color }}
              animate={{ opacity: [0.4, 0.8, 0.4], scale: [1, 1.4, 1] }}
              transition={{ duration: 2, repeat: Infinity }}
            />
          </div>
          <span className="text-[8px] font-mono font-bold tracking-wide" style={{ color: signal.color }}>{signal.label}</span>
        </div>
      </div>

      {/* Queue bars */}
      <div className="px-2.5 pb-1 space-y-1">
        <QueueBar label="NS" value={ns_queue_length} />
        <QueueBar label="EW" value={ew_queue_length} />
      </div>

      {/* Bottom status bar */}
      <div className="px-2.5 pb-2 flex items-center justify-between">
        {/* Incident badge */}
        {has_active_incident && severity ? (
          <motion.div
            className="flex items-center gap-1 px-1.5 py-0.5 rounded-md animate-pulse-neon"
            style={{ background: severity.bg, border: `1px solid ${severity.color}44` }}
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
          >
            <svg width="8" height="8" viewBox="0 0 8 8">
              <polygon points="4,0.5 7.5,7.5 0.5,7.5" fill={severity.color} />
            </svg>
            <span className="text-[7px] font-bold font-mono tracking-wide" style={{ color: severity.color }}>
              {severity.label}
            </span>
          </motion.div>
        ) : (
          <div />
        )}

        {/* Emergency vehicle */}
        {incident?.emergency_dispatched && (
          <motion.div
            className="flex items-center gap-1 px-1.5 py-0.5 rounded-md"
            style={{ background: 'rgba(0,255,255,0.08)', border: '1px solid rgba(0,255,255,0.2)' }}
            initial={{ x: 10, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
          >
            <svg width="10" height="8" viewBox="0 0 10 8">
              <rect x="0" y="1" width="8" height="5" rx="1" fill="#00FFFF" opacity="0.6" />
              <rect x="1" y="0" width="3" height="2" rx="0.5" fill="#FF3131" opacity="0.8" />
              <circle cx="2.5" cy="7" r="1" fill="#00FFFF" opacity="0.8" />
              <circle cx="6.5" cy="7" r="1" fill="#00FFFF" opacity="0.8" />
            </svg>
            <span className="text-[7px] text-neon-cyan font-mono font-bold">
              {incident.emergency_eta > 0 ? `ETA:${incident.emergency_eta}` : 'ON SITE'}
            </span>
          </motion.div>
        )}
      </div>
    </motion.div>
  );
});

export default Cell;
