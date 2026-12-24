'use client';

import React, { useState } from 'react';
import Citations from '@/components/Citations';
import ProposeWork from '@/components/ProposeWork';
import MachineSelect from '@/components/MachineSelect';
import { Async, Badge, Empty, Field, Loading, Notice, PageHeader, Panel } from '@/components/ui';
import { formatTime } from '@/utils/format';
import { apiFetch, readJson } from '@/utils/session';
import { useApi } from '@/utils/useApi';

export default function Investigations() {
  const list = useApi<any[]>('/api/investigations');
  const [machine, setMachine] = useState('');
  const [issue, setIssue] = useState('');
  const [openId, setOpenId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    setOpenId(null);
    try {
      const result = await readJson(await apiFetch('/api/investigations/run', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ machine_code: machine, issue })
      }));
      setOpenId(result.id);
      list.reload();
    } catch (err: any) {
      setError(err.message);
    }
    setBusy(false);
  };

  return (
    <>
      <PageHeader title="Investigations" lead="The local model proposes possible causes from your records and documents. They are ideas to check, not a diagnosis." />
      <Panel title="New investigation">
        <form onSubmit={run} className="space-y-4">
          <MachineSelect value={machine} onChange={setMachine} />
          <Field label="What is wrong?" hint="Describe what was seen, heard or measured, and since when."><textarea className="input" rows={3} required minLength={5} maxLength={2000} value={issue} onChange={(e) => setIssue(e.target.value)} /></Field>
          <button className="btn btn-primary" disabled={busy || !machine || issue.trim().length < 5}>{busy ? 'Investigating…' : 'Investigate'}</button>
        </form>
        {busy && <Loading>Collecting evidence and asking the model. This can take a few minutes…</Loading>}
        {error && <Notice tone="bad">{error}</Notice>}
      </Panel>
      {openId && <Result id={openId} />}
      <Panel title="Your investigations">
        <Async state={list}>{(rows) => rows.length === 0 ? <Empty>None yet.</Empty> : (
          <ul className="divide-y divide-slate-100">{rows.map((r) => (
            <li key={r.id} className="py-2"><button className="w-full text-left" aria-expanded={r.id === openId} onClick={() => setOpenId(r.id)}><span className="link">{r.machine_code}: {r.issue}</span><span className="block text-xs text-slate-600">{formatTime(r.created_at)}</span></button></li>))}
          </ul>)}</Async>
      </Panel>
    </>
  );
}

function Result({ id }: { id: string }) {
  const state = useApi(`/api/investigations/${id}`);
  return (
    <Panel title="Result">
      <Async state={state}>{(d) => (
        <div className="space-y-4 text-sm">
          <p><strong className="text-navy">{d.machine_code}:</strong> {d.summary}</p>
          <ol className="space-y-3">{d.hypotheses.map((h: any, i: number) => (
            <li key={i} className="space-y-1 rounded-lg border border-slate-200 p-3">
              <div className="flex flex-wrap items-center gap-2"><strong className="text-navy">{i + 1}. {h.cause}</strong>{h.supported ? <Badge tone="good">{`Sources ${h.evidence.map((n: number) => `[${n}]`).join(' ')}`}</Badge> : <Badge tone="warn">No source supports this</Badge>}</div>
              <p>{h.reasoning}</p><p><span className="font-semibold">To check:</span> {h.check}</p>
            </li>))}
          </ol>
          <p><span className="font-semibold">Suggested next step:</span> {d.recommended_action}</p>
          <ProposeWork key={d.id} source="INVESTIGATION" machine={d.machine_code} title={d.recommended_action} description={`Reported issue: ${d.issue}\n\nAI suggestion (not confirmed): ${d.summary}\n${d.recommended_action}`} />
          {d.missing_information.length > 0 && <div><p className="font-semibold">Missing information</p><ul className="list-disc pl-5">{d.missing_information.map((m: string, i: number) => <li key={i}>{m}</li>)}</ul></div>}
          <Citations items={d.evidence} label="Evidence the model was given" />
          <p className="text-xs text-slate-600">Model {d.model}, {formatTime(d.created_at)}. Only you and administrators can open this.</p>
        </div>)}</Async>
    </Panel>
  );
}
