import { useSimulationStore } from '../store/simulationStore';
import Cell from './Cell';

export default function Grid() {
  const gridState = useSimulationStore((s) => s.gridState);
  const activeIncidents = useSimulationStore((s) => s.activeIncidents);
  const selectedCell = useSimulationStore((s) => s.selectedCell);
  const setSelectedCell = useSimulationStore((s) => s.setSelectedCell);

  if (!gridState.length) {
    return (
      <div className="flex items-center justify-center h-full text-gray-500 bg-grid-pattern">
        <div className="text-center p-8 rounded-2xl bg-surface-card/80 border border-border backdrop-blur-sm">
          <svg width="64" height="64" viewBox="0 0 64 64" className="mx-auto mb-4 opacity-40">
            <rect x="4" y="4" width="56" height="56" rx="8" fill="none" stroke="#39FF14" strokeWidth="1.5" />
            <line x1="20" y1="4" x2="20" y2="60" stroke="#39FF14" strokeWidth="0.5" opacity="0.3" />
            <line x1="36" y1="4" x2="36" y2="60" stroke="#39FF14" strokeWidth="0.5" opacity="0.3" />
            <line x1="52" y1="4" x2="52" y2="60" stroke="#39FF14" strokeWidth="0.5" opacity="0.3" />
            <line x1="4" y1="20" x2="60" y2="20" stroke="#39FF14" strokeWidth="0.5" opacity="0.3" />
            <line x1="4" y1="36" x2="60" y2="36" stroke="#39FF14" strokeWidth="0.5" opacity="0.3" />
            <line x1="4" y1="52" x2="60" y2="52" stroke="#39FF14" strokeWidth="0.5" opacity="0.3" />
            <circle cx="20" cy="20" r="4" fill="#39FF14" opacity="0.2" />
            <circle cx="36" cy="36" r="4" fill="#FFE600" opacity="0.2" />
            <circle cx="52" cy="20" r="4" fill="#FF3131" opacity="0.2" />
          </svg>
          <div className="text-sm text-gray-400 mb-1">4x4 Traffic Grid Simulation</div>
          <div className="text-xs text-gray-600">
            Press <span className="text-neon-green font-semibold px-1.5 py-0.5 rounded bg-neon-green/10 border border-neon-green/20">RESET</span> to initialize
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex items-center justify-center p-6 bg-grid-pattern">
      <div className="relative">
        {/* Road labels */}
        <div className="absolute -top-5 left-0 right-0 flex justify-around text-[8px] text-gray-600 font-mono">
          {['Col 0', 'Col 1', 'Col 2', 'Col 3'].map((l) => <span key={l}>{l}</span>)}
        </div>
        <div className="absolute -left-10 top-0 bottom-0 flex flex-col justify-around text-[8px] text-gray-600 font-mono">
          {['Row 0', 'Row 1', 'Row 2', 'Row 3'].map((l) => <span key={l}>{l}</span>)}
        </div>

        {/* Grid */}
        <div className="grid grid-cols-4 gap-2 p-1 rounded-2xl bg-surface-light/50 border border-border">
          {gridState.flat().map((intersection) => {
            const cellIncidents = activeIncidents.filter(
              (inc) => inc.location[0] === intersection.row && inc.location[1] === intersection.col
            );
            const isSelected =
              selectedCell !== null &&
              selectedCell[0] === intersection.row &&
              selectedCell[1] === intersection.col;

            return (
              <Cell
                key={`${intersection.row}-${intersection.col}`}
                intersection={intersection}
                isSelected={isSelected}
                incidents={cellIncidents}
                onClick={() => setSelectedCell([intersection.row, intersection.col])}
              />
            );
          })}
        </div>
      </div>
    </div>
  );
}
