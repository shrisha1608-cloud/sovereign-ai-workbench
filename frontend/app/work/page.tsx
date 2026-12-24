'use client';

import React, { useState } from 'react';
import ProposeWork from '@/components/ProposeWork';
import { Async, Badge, Dialog, Empty, Field, Notice, PageHeader, Panel } from '@/components/ui';
import { formatTime, readable } from '@/utils/format';
import { apiFetch, getUser, readJson } from '@/utils/session';
import { useApi } from '@/utils/useApi';

type Action = { title: string; button: string; noteLabel: string; noteRequired: boolean; send: (note: string) => Promise<Response> };

const send = (method: string, path: string, body: object) =>
  apiFetch(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

export default function Work() {
  const recommendations = useApi<any[]>('/api/recommendations');
  const orders = useApi<any[]>('/api/work-orders');
  const [action, setAction] = useState<Action | null>(null);
  const role = getUser()?.role ?? '';
  const canDecide = role === 'ADMIN' || role === 'MANAGER';
  const reload = () => { recommendations.reload(); orders.reload(); };

  const decide = (r: any, verb: 'approve' | 'reject'): Action => ({
    title: `${verb === 'approve' ? 'Approve' : 'Reject'}: ${r.title}`, button: verb === 'approve' ? 'Approve and create work order' : 'Reject',
    noteLabel: verb === 'approve' ? 'Note (optional)' : 'Reason', noteRequired: verb === 'reject',
    send: (note) => send('POST', `/api/recommendations/${r.id}/${verb}`, { note }),
  });
  const move = (o: any, status: string, title: string, noteLabel: string): Action => ({
    title: `${title}: ${o.number}`, button: title, noteLabel, noteRequired: status !== 'IN_PROGRESS',
    send: (note) => send('PUT', `/api/work-orders/${o.id}`, { status, note }),
  });

  return (
    <>
      <PageHeader title="Work" lead="The AI and your colleagues propose work. Only a manager's approval creates a work order.">
        <ProposeWork source="MANUAL" onSaved={reload} />
      </PageHeader>
      <Panel title="Waiting for a decision">
        <Async state={recommendations}>{(all) => {
          const waiting = all.filter((r) => r.status === 'PENDING');
          return waiting.length === 0 ? <Empty>Nothing is waiting.</Empty> : (
            <ul className="divide-y divide-slate-100">{waiting.map((r) => (
              <li key={r.id} className="space-y-2 py-3 text-sm">
                <div className="flex flex-wrap items-center gap-2"><strong className="text-navy">{r.machine_code}: {r.title}</strong><Badge>{r.priority}</Badge></div>
                <p className="whitespace-pre-wrap" style={{ overflowWrap: 'anywhere' }}>{r.description}</p>
                <p className="text-xs text-slate-600">{r.source === 'MANUAL' ? 'Proposed' : `From ${readable(r.source).toLowerCase()}, sent`} by {r.created_by}, {formatTime(r.created_at)}</p>
                {canDecide && <div className="flex gap-2"><button className="btn btn-primary" aria-label={`Approve ${r.title}`} onClick={() => setAction(decide(r, 'approve'))}>Approve</button><button className="btn btn-danger" aria-label={`Reject ${r.title}`} onClick={() => setAction(decide(r, 'reject'))}>Reject</button></div>}
              </li>))}
            </ul>);
        }}</Async>
      </Panel>
      <Panel title="Work orders">
        <Async state={orders}>{(list) => list.length === 0 ? <Empty>No work orders yet.</Empty> : (
          <ul className="divide-y divide-slate-100">{list.map((o) => (
            <li key={o.id} className="space-y-2 py-3 text-sm">
              <div className="flex flex-wrap items-center gap-2"><strong className="text-navy">{o.number}, {o.machine_code}: {o.title}</strong><Badge>{o.priority}</Badge><Badge>{o.status}</Badge></div>
              <p className="whitespace-pre-wrap" style={{ overflowWrap: 'anywhere' }}>{o.description}</p>
              {o.completion_note && <p><span className="font-semibold">Note:</span> {o.completion_note}</p>}
              <p className="text-xs text-slate-600">Approved by {o.approved_by}, {formatTime(o.created_at)}{o.completed_at && `. Closed ${formatTime(o.completed_at)}`}</p>
              {role !== 'VIEWER' && (o.status === 'OPEN' || o.status === 'IN_PROGRESS') && (
                <div className="flex flex-wrap gap-2">
                  {o.status === 'OPEN' && <button className="btn btn-secondary" aria-label={`Start ${o.number}`} onClick={() => setAction(move(o, 'IN_PROGRESS', 'Start', 'Note (optional)'))}>Start</button>}
                  <button className="btn btn-secondary" aria-label={`Finish ${o.number}`} onClick={() => setAction(move(o, 'DONE', 'Finish', 'What was done?'))}>Finish</button>
                  {canDecide && <button className="btn btn-danger" aria-label={`Cancel ${o.number}`} onClick={() => setAction(move(o, 'CANCELLED', 'Cancel order', 'Reason'))}>Cancel order</button>}
                </div>)}
            </li>))}
          </ul>)}</Async>
      </Panel>
      <Panel title="Rejected proposals">
        <Async state={recommendations}>{(all) => {
          const rejected = all.filter((r) => r.status === 'REJECTED');
          return rejected.length === 0 ? <Empty>None.</Empty> : <ul className="divide-y divide-slate-100 text-sm">{rejected.map((r) => <li key={r.id} className="py-2"><strong className="text-navy">{r.machine_code}: {r.title}</strong><p>{r.decision_note}</p><p className="text-xs text-slate-600">{r.decided_by}, {formatTime(r.decided_at)}</p></li>)}</ul>;
        }}</Async>
      </Panel>
      {action && <ActionDialog action={action} onClose={() => setAction(null)} onDone={() => { setAction(null); reload(); }} />}
    </>
  );
}

function ActionDialog({ action, onClose, onDone }: { action: Action; onClose: () => void; onDone: () => void }) {
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await readJson(await action.send(note));
      onDone();
    } catch (err: any) {
      setError(err.message);
      setBusy(false);
    }
  };
  return (
    <Dialog title={action.title} onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        <Field label={action.noteLabel}><textarea className="input" rows={3} maxLength={2000} required={action.noteRequired} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        {error && <Notice tone="bad">{error}</Notice>}
        <div className="flex flex-wrap gap-2"><button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : action.button}</button><button type="button" className="btn btn-secondary" onClick={onClose}>Go back</button></div>
      </form>
    </Dialog>
  );
}
