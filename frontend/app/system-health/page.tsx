'use client';

import React from 'react';
import { Async, Badge, PageHeader, Panel } from '@/components/ui';
import { useApi } from '@/utils/useApi';

function uptime(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  return hours >= 24 ? `${Math.floor(hours / 24)} d ${hours % 24} h` : `${hours} h ${Math.floor((seconds % 3600) / 60)} min`;
}

export default function SystemHealth() {
  const health = useApi('/api/system/health');
  return (
    <>
      <PageHeader title="System health" lead="Measured when you open this page.">
        <button className="btn btn-secondary" onClick={health.reload}>Check again</button>
      </PageHeader>
      <Async state={health}>{(h) => (
        <>
          <Panel title="Services">
            <ul className="divide-y divide-slate-100">{h.checks.map((c: any) => (
              <li key={c.name} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                <div className="min-w-0"><div className="font-semibold text-navy">{c.name}</div><div className="text-slate-600" style={{ overflowWrap: 'anywhere' }}>{c.detail}</div></div>
                <div className="flex items-center gap-3"><span className="text-xs text-slate-600">{c.latency_ms} ms</span><Badge tone={c.ok ? 'good' : 'bad'}>{c.ok ? 'Working' : 'Not working'}</Badge></div>
              </li>))}
            </ul>
          </Panel>
          <Panel title="Server">
            <dl className="grid gap-3 text-sm sm:grid-cols-3">
              <div><dt className="text-slate-600">Running for</dt><dd className="font-semibold text-navy">{uptime(h.uptime_seconds)}</dd></div>
              <div><dt className="text-slate-600">Free disk space</dt><dd className="font-semibold text-navy">{h.disk_free_gb} of {h.disk_total_gb} GB</dd></div>
              <div><dt className="text-slate-600">External services</dt><dd className="font-semibold text-navy">{h.external_apis_allowed ? 'Allowed by configuration' : 'Not allowed by configuration'}</dd></div>
            </dl>
          </Panel>
        </>
      )}</Async>
    </>
  );
}
