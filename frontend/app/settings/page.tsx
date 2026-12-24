'use client';

import React, { useState } from 'react';
import UserAdmin from '@/components/UserAdmin';
import { Async, Notice, PageHeader, Panel } from '@/components/ui';
import { apiFetch, readJson } from '@/utils/session';
import { useApi } from '@/utils/useApi';

export default function SettingsPage() {
  const config = useApi('/api/settings');
  return (
    <>
      <PageHeader title="Settings" lead="Accounts and the configuration this server runs with." />
      <Async state={config}>{(c) => (
        <>
          <UserAdmin />
          {c.demo_mode && <DemoData />}
          <Panel title="Configuration">
            <p className="text-sm text-slate-600">Change these in the .env file on the server, then restart it.</p>
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">{[
              ['Version', c.version], ['Environment', c.environment], ['Model server type', c.ai_provider], ['Search index', c.vector_store],
              ['External services', c.allow_external_apis ? 'Allowed' : 'Not allowed'], ['Demo mode', c.demo_mode ? 'On' : 'Off'],
              ['Largest upload', `${c.max_upload_mb} MB`], ['Session length', `${c.session_minutes} minutes`],
              ['Login lock', `${c.login_max_failures} failures in ${c.login_window_minutes} minutes`],
            ].map(([k, v]) => <div key={k} className="flex justify-between gap-3 border-b border-slate-100 py-1"><dt className="text-slate-600">{k}</dt><dd className="text-right font-semibold text-navy">{v}</dd></div>)}</dl>
          </Panel>
        </>
      )}</Async>
    </>
  );
}

function DemoData() {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);
  const load = async () => {
    setBusy(true);
    setResult(null);
    try {
      setResult({ ok: true, text: (await readJson(await apiFetch('/api/demo/seed', { method: 'POST' }))).message });
    } catch (err: any) {
      setResult({ ok: false, text: `No demo data was loaded. ${err.message}` });
    }
    setBusy(false);
  };
  return (
    <Panel title="Demo data">
      <p className="text-sm text-slate-600">Adds three sample machines marked "(demo)", a sample manual and work history. Use it on a test server only.</p>
      {result && <Notice tone={result.ok ? 'good' : 'bad'}>{result.text}</Notice>}
      <button className="btn btn-secondary" disabled={busy} onClick={load}>{busy ? 'Loading demo data…' : 'Load demo data'}</button>
    </Panel>
  );
}
