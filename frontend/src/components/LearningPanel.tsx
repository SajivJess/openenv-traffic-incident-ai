import { motion } from 'framer-motion';
import { useSimulationStore } from '../store/simulationStore';

const FLOW_STEPS = [
  { label: 'BAD ACTION', color: '#FF3131', icon: 'X' },
  { label: 'JUDGE FLAGS', color: '#FFE600', icon: '?' },
  { label: 'BUFFER STORES', color: '#FF6B00', icon: '+' },
  { label: 'GRPO TRAINS', color: '#BF40FF', icon: '*' },
  { label: 'MODEL IMPROVES', color: '#39FF14', icon: '>' },
];

export default function LearningPanel() {
  const learningState = useSimulationStore((s) => s.learningState);
  const bufferPct = Math.min((learningState.bufferSize / learningState.bufferCapacity) * 100, 100);

  const statusConfig = {
    idle: { color: '#666', label: 'WAITING' },
    collecting: { color: '#FFE600', label: 'COLLECTING' },
    training: { color: '#BF40FF', label: 'TRAINING' },
  }[learningState.trainingStatus];

  return (
    <div className="bg-surface-card rounded-xl p-3 border border-border">
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <span className="text-[10px] font-mono font-bold text-white tracking-wide">RLAIF LEARNING LOOP</span>
        <div className="flex items-center gap-1">
          <div className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: statusConfig.color }} />
          <span className="text-[8px] font-mono" style={{ color: statusConfig.color }}>{statusConfig.label}</span>
        </div>
      </div>

      {/* Flow diagram */}
      <div className="flex items-center justify-between mb-3 px-1">
        {FLOW_STEPS.map((step, i) => (
          <div key={step.label} className="flex items-center">
            <div className="flex flex-col items-center">
              <div
                className="w-6 h-6 rounded-md flex items-center justify-center text-[10px] font-bold font-mono border"
                style={{
                  backgroundColor: `${step.color}15`,
                  borderColor: `${step.color}30`,
                  color: step.color,
                }}
              >
                {step.icon}
              </div>
              <span className="text-[6px] font-mono mt-0.5 text-gray-600 text-center leading-tight w-12">
                {step.label}
              </span>
            </div>
            {i < FLOW_STEPS.length - 1 && (
              <svg width="12" height="8" viewBox="0 0 12 8" className="mx-0.5 opacity-30">
                <line x1="0" y1="4" x2="10" y2="4" stroke="#39FF14" strokeWidth="1" />
                <polygon points="8,1 12,4 8,7" fill="#39FF14" />
              </svg>
            )}
          </div>
        ))}
      </div>

      {/* Buffer progress */}
      <div className="mb-2">
        <div className="flex items-center justify-between mb-1">
          <span className="text-[9px] text-gray-500 font-mono">NEGATIVE BUFFER</span>
          <span className="text-[9px] font-mono font-bold" style={{ color: bufferPct >= 100 ? '#39FF14' : '#FFE600' }}>
            {learningState.bufferSize}/{learningState.bufferCapacity}
          </span>
        </div>
        <div className="h-2 rounded-full bg-surface border border-border-light/30 overflow-hidden">
          <motion.div
            className="h-full rounded-full"
            style={{ backgroundColor: bufferPct >= 100 ? '#39FF14' : bufferPct > 60 ? '#FFE600' : '#FF6B00' }}
            initial={false}
            animate={{ width: `${bufferPct}%` }}
            transition={{ type: 'spring', stiffness: 200, damping: 25 }}
          />
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 gap-2">
        <div className="bg-surface rounded-lg px-2 py-1.5 border border-border-light/20">
          <div className="text-[8px] text-gray-600 font-mono">CORRECTIONS</div>
          <div className="text-sm font-bold font-mono text-neon-orange">{learningState.totalCorrections}</div>
        </div>
        <div className="bg-surface rounded-lg px-2 py-1.5 border border-border-light/20">
          <div className="text-[8px] text-gray-600 font-mono">FINE-TUNES</div>
          <div className="text-sm font-bold font-mono text-neon-purple">
            {Math.floor(learningState.totalCorrections / learningState.bufferCapacity)}
          </div>
        </div>
      </div>

      {/* Last correction */}
      {learningState.lastCorrection && (
        <div className="mt-2 bg-surface rounded-lg px-2 py-1.5 border border-neon-red/10">
          <div className="text-[8px] text-gray-600 font-mono mb-0.5">LAST CORRECTION (Step {learningState.lastCorrection.step})</div>
          <div className="text-[9px] font-mono">
            <span className="text-neon-red">{learningState.lastCorrection.original}</span>
            <span className="text-gray-600 mx-1">-&gt;</span>
            <span className="text-neon-green">{learningState.lastCorrection.corrected}</span>
          </div>
        </div>
      )}
    </div>
  );
}
