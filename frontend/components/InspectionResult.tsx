import React from 'react';
import { Badge } from '@/components/ui';
import { formatTime } from '@/utils/format';

export default function InspectionResult({ r }: { r: any }) {
  return (
    <div className="space-y-2 text-sm">
      <div className="flex flex-wrap items-center gap-2"><strong className="text-navy">{r.machine_code}: {r.component}</strong><Badge>{r.severity}</Badge>{r.image_quality === 'UNCLEAR' && <Badge tone="warn">Picture unclear</Badge>}</div>
      <p>{r.visible_condition}</p>
      {r.findings.length === 0 ? <p className="text-slate-600">The model reported no visible defect.</p> : (
        <ul className="space-y-1">{r.findings.map((f: any, i: number) => <li key={i} className="flex flex-wrap items-center gap-2"><Badge>{f.severity}</Badge>{f.description}</li>)}</ul>)}
      <p><span className="font-semibold">Suggested check:</span> {r.recommended_action}</p>
      <p className="text-xs text-slate-600">{r.filename}, {formatTime(r.timestamp)}, model {r.model}</p>
    </div>
  );
}
