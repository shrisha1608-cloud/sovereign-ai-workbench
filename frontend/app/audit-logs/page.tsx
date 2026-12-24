'use client';

import React, { useState } from 'react';
import { Async, Badge, Empty, Field, Loading, Notice, PageHeader, Panel } from '@/components/ui';
import { formatTime, readable } from '@/utils/format';
import { apiFetch, readJson } from '@/utils/session';
import { useApi } from '@/utils/useApi';

export default function AuditTrail() {
  const state = useApi<any[]>('/api/audit-logs?limit=500');
  const [term, setTerm] = useState('');
  return (
    <>
      <PageHeader title="Audit trail" lead="The latest 500 recorded actions. Each entry is signed together with the one before it." />
      <Verify />
      <Panel>
        <Field label="Filter by person, action or resource"><input className="input max-w-md" type="search" value={term} onChange={(e) => setTerm(e.target.value)} /></Field>
        <Async state={state}>{(logs) => {
          const shown = logs.filter((l) => `${l.user ?? ''} ${l.action} ${readable(l.action)} ${l.resource} ${l.details ?? ''}`.toLowerCase().includes(term.toLowerCase()));
          return shown.length === 0 ? <Empty>{term ? `Nothing matches "${term}".` : 'Nothing has been recorded yet.'}</Empty> : (
            <div className="overflow-x-auto"><table className="table min-w-[720px]">
              <thead><tr><th scope="col">No.</th><th scope="col">Time</th><th scope="col">Person</th><th scope="col">Action</th><th scope="col">Resource</th><th scope="col">Details</th><th scope="col">Result</th></tr></thead>
              <tbody>{shown.map((l) => <tr key={l.id}><td>{l.seq ?? '–'}</td><td className="whitespace-nowrap">{formatTime(l.timestamp)}</td><td>{l.user ?? 'Unknown'}</td><td>{readable(l.action)}</td><td>{l.resource}</td><td>{l.details}</td><td><Badge>{l.status}</Badge></td></tr>)}</tbody>
            </table></div>);
        }}</Async>
      </Panel>
    </>
  );
}

function Verify() {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState('');
  const check = async () => {
    setBusy(true);
    setResult(null);
    setError('');
    try {
      setResult(await readJson(await apiFetch('/api/audit-logs/verify')));
    } catch (err: any) {
      setError(`The log could not be checked. ${err.message}`);
    }
    setBusy(false);
  };
  return (
    <Panel title="Has the log been changed?" action={<button className="btn btn-secondary" disabled={busy} onClick={check}>Check all entries</button>}>
      {busy && <Loading>Checking every entry…</Loading>}
      {error && <Notice tone="bad">{error}</Notice>}
      {result && !result.ok && <Notice tone="bad">The log was tampered with or damaged. {result.problem.reason}.</Notice>}
      {result?.ok && <Notice tone="good">
        <p>All {result.entries} signed entries are unchanged and complete.{result.older_entries > 0 && ` ${result.older_entries} older entries were written before signing existed and cannot be checked.`}</p>
        <p className="mt-2">Write this down outside this system. If a later check shows a lower number, or entry {result.entries} gets another fingerprint, the end of the log was replaced.</p>
        <p className="mt-1 font-mono text-xs">{result.entries}: {result.latest_fingerprint}</p>
      </Notice>}
    </Panel>
  );
}
