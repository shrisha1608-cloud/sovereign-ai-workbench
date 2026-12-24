'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import MachineSelect from '@/components/MachineSelect';
import { Dialog, Field, Notice } from '@/components/ui';
import { apiFetch, getUser, readJson } from '@/utils/session';

type Props = { machine?: string; title?: string; description?: string; source: string; label?: string; onSaved?: () => void };

/** Turns a suggestion into a recommendation, which a manager must approve before it becomes work. */
export default function ProposeWork({ label = 'Propose work', ...props }: Props) {
  const [open, setOpen] = useState(false);
  const [done, setDone] = useState(false);
  if (getUser()?.role === 'VIEWER') return null;
  if (done) return <p role="status" className="text-sm text-emerald-800">Proposed. A manager must approve it on <Link className="link" href="/work">Work</Link>.</p>;
  return (
    <>
      <button type="button" className="btn btn-secondary" onClick={() => setOpen(true)}>{label}</button>
      {open && <Form {...props} onClose={() => setOpen(false)} onSaved={() => { setOpen(false); if (props.onSaved) props.onSaved(); else setDone(true); }} />}
    </>
  );
}

function Form({ machine = '', title = '', description = '', source, onClose, onSaved }: Props & { onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState({ machine_code: machine, title: title.slice(0, 200), description: description.slice(0, 5000), priority: 'NORMAL' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await readJson(await apiFetch('/api/recommendations', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...form, source }) }));
      onSaved();
    } catch (err: any) {
      setError(err.message);
      setBusy(false);
    }
  };
  return (
    <Dialog title="Propose work" onClose={onClose}>
      <form onSubmit={save} className="space-y-3">
        <p className="text-sm text-slate-600">Everyone who is signed in can read a proposal. Remove confidential details from the text.</p>
        <MachineSelect value={form.machine_code} onChange={(machine_code) => setForm({ ...form, machine_code })} />
        <Field label="What should be done?"><input className="input" required minLength={3} maxLength={200} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
        <Field label="Why, and how?"><textarea className="input" required minLength={3} maxLength={5000} rows={5} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        <Field label="Priority"><select className="input" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>{['LOW', 'NORMAL', 'HIGH', 'URGENT'].map((p) => <option key={p}>{p}</option>)}</select></Field>
        {error && <Notice tone="bad">{error}</Notice>}
        <div className="flex gap-2"><button className="btn btn-primary" disabled={busy || !form.machine_code}>{busy ? 'Sending…' : 'Send for approval'}</button><button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button></div>
      </form>
    </Dialog>
  );
}
