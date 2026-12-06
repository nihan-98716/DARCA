import React from "react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
  PieChart,
  Pie,
} from "recharts";

// Custom modern chart tooltip styled with DARCA theme
function CustomChartTooltip({ active, payload, label }) {
  if (active && payload && payload.length) {
    return (
      <div className="rounded-lg border border-line bg-surface p-2.5 shadow-md text-xs font-sans">
        <p className="font-semibold text-ink mb-1">{label}</p>
        {payload.map((entry, index) => (
          <div key={`item-${index}`} className="flex items-center justify-between gap-3 text-[11px]">
            <span className="flex items-center gap-1.5 text-ink-2">
              <span
                className="w-2 h-2 rounded-full"
                style={{ backgroundColor: entry.color || entry.fill }}
              />
              {entry.name}:
            </span>
            <span className="font-mono font-medium text-ink tabular">{entry.value}</span>
          </div>
        ))}
      </div>
    );
  }
  return null;
}

// 1. Forensic Ingestion & Ledger Activity Area Chart
export function ForensicActivityChart({ data, height = 220 }) {
  const defaultData = [
    { time: "04:00", ingests: 3, commits: 1, verifications: 8 },
    { time: "08:00", ingests: 7, commits: 3, verifications: 14 },
    { time: "12:00", ingests: 12, commits: 6, verifications: 28 },
    { time: "16:00", ingests: 9, commits: 4, verifications: 19 },
    { time: "20:00", ingests: 15, commits: 8, verifications: 34 },
    { time: "24:00", ingests: 6, commits: 3, verifications: 16 },
  ];

  const chartData = data && data.length ? data : defaultData;

  return (
    <div className="w-full" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={chartData} margin={{ top: 10, right: 10, left: -25, bottom: 0 }}>
          <defs>
            <linearGradient id="colorIngests" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#0F5C5A" stopOpacity={0.45} />
              <stop offset="95%" stopColor="#0F5C5A" stopOpacity={0.02} />
            </linearGradient>
            <linearGradient id="colorCommits" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#8A6B29" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#8A6B29" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--line)" opacity={0.6} />
          <XAxis
            dataKey="time"
            tick={{ fontSize: 11, fill: "var(--ink-3)" }}
            tickLine={false}
            axisLine={{ stroke: "var(--line)" }}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "var(--ink-3)" }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip content={<CustomChartTooltip />} />
          <Area
            type="monotone"
            dataKey="ingests"
            name="Evidence Ingests"
            stroke="#0F5C5A"
            strokeWidth={2}
            fillOpacity={1}
            fill="url(#colorIngests)"
          />
          <Area
            type="monotone"
            dataKey="commits"
            name="Merkle Commits"
            stroke="#8A6B29"
            strokeWidth={2}
            fillOpacity={1}
            fill="url(#colorCommits)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

// 2. FFT / DCT Spectral Energy Distribution Bar Chart
export function SpectraDensityChart({ data, height = 180 }) {
  const defaultSpectra = [
    { band: "DC", power: 92, threshold: 100 },
    { band: "LF-1", power: 74, threshold: 80 },
    { band: "LF-2", power: 58, threshold: 70 },
    { band: "MF-1", power: 41, threshold: 50 },
    { band: "MF-2", power: 29, threshold: 45 },
    { band: "HF-1", power: 18, threshold: 30 },
    { band: "HF-2", power: 12, threshold: 25 },
    { band: "Nyq", power: 7, threshold: 15 },
  ];

  const chartData = data && data.length ? data : defaultSpectra;

  return (
    <div className="w-full" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} margin={{ top: 8, right: 8, left: -25, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--line)" opacity={0.5} />
          <XAxis
            dataKey="band"
            tick={{ fontSize: 10, fill: "var(--ink-3)", fontFamily: "monospace" }}
            tickLine={false}
            axisLine={{ stroke: "var(--line)" }}
          />
          <YAxis
            tick={{ fontSize: 10, fill: "var(--ink-3)" }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip content={<CustomChartTooltip />} />
          <Bar dataKey="power" name="Spectral Magnitude (dB)" radius={[4, 4, 0, 0]}>
            {chartData.map((entry, index) => (
              <Cell
                key={`cell-${index}`}
                fill={entry.power > entry.threshold ? "var(--danger)" : "var(--accent)"}
                opacity={0.85}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

// 3. Epoch Verification & Chain Breakdown Pie Chart
export function LedgerStatusDonut({ valid = 1, flagged = 0, pending = 0, height = 140 }) {
  const allZero = valid === 0 && flagged === 0 && pending === 0;
  const rawData = [
    { name: "Certified Intact", value: allZero ? 1 : valid, color: "var(--success)" },
    { name: "Pending Ingest", value: pending, color: "var(--warning)" },
    { name: "Anomalies / Quarantined", value: flagged, color: "var(--danger)" },
  ];
  const data = rawData.filter((d) => d.value > 0);

  return (
    <div className="w-full flex items-center justify-center" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Tooltip content={<CustomChartTooltip />} />
          <Pie
            data={data}
            innerRadius={36}
            outerRadius={56}
            paddingAngle={4}
            dataKey="value"
          >
            {data.map((entry, index) => (
              <Cell key={`slice-${index}`} fill={entry.color} />
            ))}
          </Pie>
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
