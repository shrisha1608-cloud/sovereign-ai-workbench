'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { Async, Dialog, Empty, Field, Notice, PageHeader, Panel } from '@/components/ui';
import { apiFetch, getUser, readJson } from '@/utils/session';
import { useApi } from '@/utils/useApi';

const EMPTY = { machine_code: '', name: '', category: '', department: '', location: '' };

export default function Machines() {
  const state = useApi<any[]>('/api/machines');
  const [adding, setAdding] = useState(false);
  return (
    <>
      <PageHeader title="Machines" lead="Open a machine to see its records.">
        {getUser()?.role !== 'VIEWER' && <button className="btn btn-primary" onClick={() => setAdding(true)}>Register a machine</button>}
      </PageHeader>
      <Async state={state}>{(list) => list.length === 0 ? <Panel><Empty>No machines are registered yet.</Empty></Panel> : (
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{list.map((m) => (
          <li key={m.id} className="panel min-w-0">
            <Link className="link break-words text-base" href={`/machines/${encodeURIComponent(m.machine_code)}`}>{m.machine_code}</Link>
            <p className="break-words text-sm">{m.name}</p>
            <p className="break-words text-xs text-slate-600">{[m.category, m.department, m.location].filter(Boolean).join(', ')}</p>
          </li>))}
        </ul>)}</Async>
      {adding && <Register onClose={() => setAdding(false)} onSaved={() => { setAdding(false); state.reload(); }} />}
    </>
  );
}

function Register({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await readJson(await apiFetch('/api/machines', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(form) }));
      onSaved();
    } catch (err: any) {
      setError(err.message);
      setBusy(false);
    }
  };
  const input = (key: keyof typeof EMPTY, label: string, required = false, hint?: string) => (
    <Field label={label} hint={hint}><input className="input" required={required} value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} /></Field>);
  return (
    <Dialog title="Register a machine" onClose={onClose}>
      <form onSubmit={save} className="space-y-3">
        {input('machine_code', 'Code', true, 'For example PUMP-014. Letters, digits, dot, dash and underscore.')}
        {input('name', 'Name', true)}{input('category', 'Type', true, 'For example feed pump')}{input('department', 'Department')}{input('location', 'Location')}
        {error && <Notice tone="bad">{error}</Notice>}
        <div className="flex gap-2"><button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Register'}</button><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button></div>
      </form>
    </Dialog>
  );
}
