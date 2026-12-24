'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import ProposeWork from '@/components/ProposeWork';
import { Async, Badge, Empty, Field, PageHeader, Panel } from '@/components/ui';
import { formatTime } from '@/utils/format';
import { useApi } from '@/utils/useApi';

const KINDS: Record<string, { label: string; href: string }> = {
  SENSOR_DATA: { label: 'Sensor data', href: '/data-analysis' },
  INSPECTION: { label: 'Picture inspection', href: '/inspection' },
  INVESTIGATION: { label: 'Investigation', href: '/investigation' },
  RECOMMENDATION: { label: 'Proposal', href: '/work' },
  WORK_ORDER: { label: 'Work order', href: '/work' },
  MAINTENANCE: { label: 'Maintenance record', href: '' },
  DOCUMENT: { label: 'Document', href: '/documents' },
};

export default function MachinePage() {
  const code = useParams<{ code: string }>().code;
  const machine = useApi(`/api/machines/${code}`);
  const timeline = useApi<any[]>(`/api/machines/${code}/timeline`);
  const [kind, setKind] = useState('');
  return (
    <>
      <Link className="link text-sm" href="/machines">All machines</Link>
      <Async state={machine}>{(m) => (
        <>
          <PageHeader title={`${m.machine_code}: ${m.name}`} lead={[m.category, m.department, m.location].filter(Boolean).join(', ')}>
            <ProposeWork source="MANUAL" machine={m.machine_code} onSaved={timeline.reload} />
          </PageHeader>
          <Panel title="Timeline">
            <div className="max-w-xs"><Field label="Show"><select className="input" value={kind} onChange={(e) => setKind(e.target.value)}><option value="">Everything</option>{Object.entries(KINDS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</select></Field></div>
            <Async state={timeline}>{(all) => {
              const events = all.filter((e) => !kind || e.type === kind);
              return events.length === 0 ? <Empty>{kind ? 'Nothing of this kind yet.' : 'Nothing is recorded for this machine yet.'}</Empty> : (
                <ol className="border-l-2 border-slate-200">{events.map((e) => (
                  <li key={`${e.type}${e.id}`} className="relative space-y-1 pb-5 pl-5 text-sm">
                    <span aria-hidden="true" className="absolute -left-[7px] top-1.5 h-3 w-3 rounded-full border-2 border-white bg-blue-700" />
                    <p className="text-xs text-slate-600">{e.time ? formatTime(e.time) : 'No exact date'}, {KINDS[e.type].label}</p>
                    <div className="flex flex-wrap items-center gap-2">{KINDS[e.type].href ? <Link className="link min-w-0 break-words" href={KINDS[e.type].href}>{e.title}</Link> : <strong className="text-navy">{e.title}</strong>}{e.status && <Badge>{e.status}</Badge>}</div>
                    {e.detail && <p className="whitespace-pre-wrap" style={{ overflowWrap: 'anywhere' }}>{e.detail}</p>}
                  </li>))}
                </ol>);
            }}</Async>
          </Panel>
        </>)}</Async>
    </>
  );
}
