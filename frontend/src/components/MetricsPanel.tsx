import { XAxis, YAxis, Tooltip, ResponsiveContainer, Area, AreaChart } from 'recharts';
import { useSimulationStore } from '../store/simulationStore';

function StatCard({ label, value, color, unit }: { label: string; value: string | number; color: string; unit?: string }) {
  return (
    <div className="bg-surface-card rounded-xl p-2.5 border border-border hover:border-border-light transition-colors">
      <div className="text-[9px] text-gray-600 font-mono tracking-wider mb-1">{label}</div>
      <div className="flex items-baseline gap-0.5">
        <span className="text-lg font-bold font-mono" style={{ color }}>{value}</span>
        {unit && <span className="text-[9px] text-gray-600 font-mono">{unit}</span>}
      </div>
    </div>
  );
}

function MiniChart({ data, dataKey, color, title }: { data: any[]; dataKey: string; color: string; title: string }) {
  return (
    <div className="bg-surface-card rounded-xl p-3 border border-border">
      <div className="text-[9px] text-gray-500 font-mono tracking-wider mb-2">{title}</div>
      <ResponsiveContainer width="100%" height={80}>
        <AreaChart data={data}>
          <defs>
            <linearGradient id={`grad-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.2} />
              <stop offset="100%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <XAxis dataKey="step" hide />
          <YAxis hide />
          <Tooltip
            contentStyle={{
              background: '#0d0d18',
              border: '1px solid #1e1e3a',
              borderRadius: '8px',
              fontSize: 10,
              fontFamily: 'monospace',
              padding: '6px 10px',
            }}
            labelStyle={{ color: '#666', fontSize: 9 }}
            itemStyle={{ color }}
          />
          <Area
            type="monotone"
            dataKey={dataKey}
            stroke={color}
            strokeWidth={1.5}
            fill={`url(#grad-${dataKey})`}
            dot={false}
            animationDuration={300}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export default function MetricsPanel() {
  const metricsHistory = useSimulationStore((s) => s.metricsHistory);
  const globalMetrics = useSimulationStore((s) => s.globalMetrics);
  const step = useSimulationStore((s) => s.step);
  const totalReward = useSimulationStore((s) => s.totalReward);

  const chartData = metricsHistory.map((m, i) => ({
    step: i + 1,
    throughput: m.total_throughput,
    congestion: +(m.congestion_ratio * 100).toFixed(1),
    waiting: m.total_waiting_vehicles,
    wait_time: +m.avg_wait_time.toFixed(1),
  }));

  return (
    <div className="p-4 space-y-3">
      {/* Stat Cards */}
      <div className="grid grid-cols-5 gap-2">
        <StatCard label="STEP" value={step} color="#39FF14" />
        <StatCard label="REWARD" value={totalReward.toFixed(2)} color="#00FFFF" />
        <StatCard label="INCIDENTS" value={globalMetrics.active_incidents_count} color="#FF6B00" />
        <StatCard label="AVG WAIT" value={globalMetrics.avg_wait_time.toFixed(1)} color="#FFE600" unit="ticks" />
        <StatCard label="COLLISIONS" value={globalMetrics.collisions} color={globalMetrics.collisions > 0 ? '#FF3131' : '#39FF14'} />
      </div>

      {/* Charts */}
      {chartData.length > 1 ? (
        <div className="grid grid-cols-3 gap-2">
          <MiniChart data={chartData} dataKey="throughput" color="#39FF14" title="THROUGHPUT" />
          <MiniChart data={chartData} dataKey="congestion" color="#FF3131" title="CONGESTION %" />
          <MiniChart data={chartData} dataKey="waiting" color="#FFE600" title="VEHICLES WAITING" />
        </div>
      ) : (
        <div className="flex items-center justify-center py-6 bg-surface-card rounded-xl border border-border">
          <div className="text-center">
            <svg width="32" height="32" viewBox="0 0 32 32" className="mx-auto mb-2 opacity-20">
              <polyline points="4,24 10,16 16,20 22,8 28,12" fill="none" stroke="#39FF14" strokeWidth="2" />
              <line x1="4" y1="28" x2="28" y2="28" stroke="#2a2a4e" strokeWidth="1" />
              <line x1="4" y1="4" x2="4" y2="28" stroke="#2a2a4e" strokeWidth="1" />
            </svg>
            <span className="text-[10px] text-gray-600 font-mono">Charts appear after first step</span>
          </div>
        </div>
      )}
    </div>
  );
}
