'use client';

import React from 'react';
import Link from 'next/link';
import { Async, Badge, Empty, PageHeader, Panel } from '@/components/ui';
import { formatTime, readable } from '@/utils/format';
import { useApi } from '@/utils/useApi';

export default function Dashboard() {
  const overview = useApi('/api/dashboard/overview');
  const health = useApi('/api/system/health');
  return (
    <>
      <PageHeader title="Dashboard" lead="Your documents, machines and recent work.">
        <Link href="/workbench" className="btn btn-primary">Ask a question</Link>
        <Link href="/documents" className="btn btn-secondary">Upload a document</Link>
      </PageHeader>
      <Async state={overview}>{(d) => (
        <>
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {[['Documents you can read', d.counts.documents, '/documents'], ['Machines', d.counts.machines, '/machines'],
              ['Picture inspections', d.counts.inspections, '/inspection'], ['Your questions', d.counts.my_questions, '/workbench']].map(([label, value, href]) => (
              <div key={label} className="panel"><dt className="text-sm text-slate-600"><Link className="hover:underline" href={href}>{label}</Link></dt><dd className="mt-1 text-2xl font-bold text-navy">{value}</dd></div>
            ))}
          </dl>
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Recent documents" action={<Link className="link text-sm" href="/documents">All documents</Link>}>
              {d.recent_documents.length === 0 ? <Empty>No documents yet. Upload a manual to start.</Empty> : (
                <ul className="divide-y divide-slate-100">{d.recent_documents.map((doc: any) => (
                  <li key={doc.id} className="flex items-center justify-between gap-3 py-2 text-sm">
                    <div className="min-w-0"><div className="truncate font-semibold text-navy" title={doc.filename}>{doc.filename}</div><div className="text-xs text-slate-600">{formatTime(doc.uploaded_at)}</div></div>
                    <Badge>{doc.status}</Badge>
                  </li>))}
                </ul>)}
            </Panel>
            <Panel title="Recent activity">
              {d.recent_activity.length === 0 ? <Empty>Nothing has happened yet.</Empty> : (
                <ul className="divide-y divide-slate-100">{d.recent_activity.map((a: any) => (
                  <li key={a.id} className="flex items-center justify-between gap-3 py-2 text-sm">
                    <div className="min-w-0"><div className="font-semibold text-navy">{readable(a.action)}</div><div className="truncate text-xs text-slate-600" title={a.resource}>{a.resource}</div></div>
                    <span className="shrink-0 text-xs text-slate-600">{formatTime(a.timestamp)}</span>
                  </li>))}
                </ul>)}
            </Panel>
          </div>
        </>
      )}</Async>
      <Panel title="Services" action={<Link className="link text-sm" href="/system-health">Details</Link>}>
        <Async state={health}>{(h) => (
          <ul className="flex flex-wrap gap-3">{h.checks.map((c: any) => (
            <li key={c.name} className="flex items-center gap-2 text-sm">{c.name} <Badge tone={c.ok ? 'good' : 'bad'}>{c.ok ? 'Working' : 'Not working'}</Badge></li>))}
          </ul>)}
        </Async>
      </Panel>
    </>
  );
}
