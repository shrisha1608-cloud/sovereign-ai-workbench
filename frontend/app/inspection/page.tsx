'use client';

import React, { useEffect, useState } from 'react';
import InspectionResult from '@/components/InspectionResult';
import ProposeWork from '@/components/ProposeWork';
import MachineSelect from '@/components/MachineSelect';
import { Async, Empty, FileButton, Loading, Notice, PageHeader, Panel } from '@/components/ui';
import { apiFetch, readJson } from '@/utils/session';
import { useApi } from '@/utils/useApi';

export default function InspectionPage() {
  const history = useApi<any[]>('/api/inspection/history');
  const [machine, setMachine] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<any>(null);

  useEffect(() => {
    if (!file) { setPreview(''); return; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !machine) return;
    setBusy(true);
    setError('');
    setResult(null);
    try {
      const form = new FormData();
      form.append('file', file);
      form.append('machine_code', machine);
      setResult(await readJson(await apiFetch('/api/inspection/analyze', { method: 'POST', body: form })));
      history.reload();
    } catch (err: any) {
      setError(`No inspection was recorded. ${err.message}`);
    }
    setBusy(false);
  };

  return (
    <>
      <PageHeader title="Picture inspection" lead="A local vision model describes what it sees. It can be wrong: a qualified person must confirm every finding." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="New inspection">
          <form onSubmit={run} className="space-y-4">
            <MachineSelect value={machine} onChange={setMachine} />
            <FileButton variant="secondary" label={file ? 'Choose another picture' : 'Choose a picture'} accept=".png,.jpg,.jpeg" disabled={busy} onFile={(f) => { setFile(f); setResult(null); setError(''); }} />
            {preview && <img src={preview} alt={`Selected picture: ${file!.name}`} width={640} height={360} className="h-auto max-h-80 w-full rounded-lg bg-slate-100 object-contain" />}
            <div><button className="btn btn-primary" disabled={busy || !file || !machine}>{busy ? 'Inspecting…' : 'Inspect'}</button></div>
          </form>
        </Panel>
        <Panel title="Result">
          {busy && <Loading>The model is looking at the picture. This can take a minute…</Loading>}
          {error && <Notice tone="bad">{error}</Notice>}
          {result && <><InspectionResult r={result} /><ProposeWork key={result.id} source="INSPECTION" machine={result.machine_code} title={result.recommended_action} description={`AI picture inspection (not confirmed): ${result.visible_condition}\n${result.findings.map((f: any) => `${f.severity}: ${f.description}`).join('\n')}`} /></>}
          {!busy && !error && !result && <Empty>Choose a machine and a picture.</Empty>}
        </Panel>
      </div>
      <Panel title="Earlier inspections">
        <Async state={history}>{(list) => list.length === 0 ? <Empty>No inspections yet.</Empty> : <ul className="divide-y divide-slate-100">{list.map((r) => <li key={r.id} className="py-3"><InspectionResult r={r} /></li>)}</ul>}</Async>
      </Panel>
    </>
  );
}
