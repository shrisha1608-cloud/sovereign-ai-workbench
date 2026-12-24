'use client';

import React, { useState } from 'react';
import { Async, Badge, Empty, Field, Notice, PageHeader, Panel } from '@/components/ui';
import { apiFetch, getUser, readJson } from '@/utils/session';
import { useApi } from '@/utils/useApi';

export default function Models() {
  const state = useApi('/api/models');
  return (
    <>
      <PageHeader title="Models" lead="Everything runs on your own model server. This application never downloads a model.">
        <button className="btn btn-secondary" onClick={state.reload}>Check again</button>
      </PageHeader>
      <Async state={state}>{(d) => (
        <>
          {d.error && <Notice tone="bad">{d.error} Answers, investigations and picture inspection do not work until it runs. Document search does.</Notice>}
          <Panel title="In use">
            <table className="table">
              <thead><tr><th scope="col">Job</th><th scope="col">Model</th><th scope="col">State</th></tr></thead>
              <tbody>{[['Answers and investigations', d.text_model], ['Picture inspection', d.vision_model], ['Document search', d.embedding_model]].map(([job, m]: any) => (
                <tr key={job}><td>{job}</td><td className="font-semibold text-navy">{m.name}</td>
                  <td><Badge tone={m.installed ? 'good' : 'bad'}>{m.installed ? 'Installed' : d.server_reachable ? 'Not installed' : 'Unknown'}</Badge></td></tr>))}
              </tbody>
            </table>
          </Panel>
          {getUser()?.role === 'ADMIN' && d.server_reachable && <Choose key={d.text_model.name + d.vision_model.name} data={d} onSaved={state.reload} />}
        </>
      )}</Async>
    </>
  );
}

function Choose({ data, onSaved }: { data: any; onSaved: () => void }) {
  const [text, setText] = useState(data.text_model.installed ? data.text_model.name : '');
  const [vision, setVision] = useState(data.vision_model.installed ? data.vision_model.name : '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (data.installed.length === 0) return <Panel title="Choose models"><Empty>No models are installed on the model server. See docs/MODELS.md for the commands.</Empty></Panel>;

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await readJson(await apiFetch('/api/models/configure', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text_model: text || null, vision_model: vision || null })
      }));
      onSaved();
    } catch (err: any) {
      setError(err.message);
    }
    setBusy(false);
  };
  const options = [<option key="" value="">Keep the current choice</option>, ...data.installed.map((m: string) => <option key={m}>{m}</option>)];
  return (
    <Panel title="Choose models">
      <form onSubmit={save} className="grid gap-4 sm:grid-cols-2">
        <Field label="Answers and investigations"><select className="input" value={text} onChange={(e) => setText(e.target.value)}>{options}</select></Field>
        <Field label="Picture inspection" hint="Must be a vision model"><select className="input" value={vision} onChange={(e) => setVision(e.target.value)}>{options}</select></Field>
        {error && <div className="sm:col-span-2"><Notice tone="bad">{error}</Notice></div>}
        <div><button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save'}</button></div>
      </form>
    </Panel>
  );
}
