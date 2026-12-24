'use client';

import React, { useState } from 'react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Field } from '@/components/ui';

/** One column at a time, because columns have different units. */
export default function SeriesChart({ rows, xKey, series }: { rows: any[]; xKey: string; series: string[] }) {
  const [chosen, setChosen] = useState('');
  const column = series.includes(chosen) ? chosen : series[0];
  if (!column) return null;
  return (
    <div className="space-y-2">
      <div className="max-w-xs"><Field label="Column to show"><select className="input" value={column} onChange={(e) => setChosen(e.target.value)}>{series.map((s) => <option key={s}>{s}</option>)}</select></Field></div>
      <div className="h-64" role="img" aria-label={`Line chart of ${column}. The table below lists its lowest, average and highest values.`}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid stroke="#e2e8f0" vertical={false} />
            <XAxis dataKey={xKey} tick={{ fontSize: 11, fill: '#475569' }} minTickGap={40} />
            <YAxis tick={{ fontSize: 11, fill: '#475569' }} width={48} domain={['auto', 'auto']} />
            <Tooltip />
            <Line dataKey={column} stroke="#1d4ed8" strokeWidth={2} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
