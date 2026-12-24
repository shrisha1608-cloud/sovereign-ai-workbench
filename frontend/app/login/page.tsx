'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { ShieldCheck } from 'lucide-react';
import { Field, Notice } from '@/components/ui';
import { readJson, saveSession } from '@/utils/session';

async function post(path: string, body: object) {
  const res = await fetch(path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  }).catch(() => { throw new Error('The server cannot be reached.'); });
  return readJson(res);
}

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<'signin' | 'register'>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [department, setDepartment] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const switchTo = (next: 'signin' | 'register') => { setMode(next); setError(''); setNotice(''); };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setNotice('');
    setBusy(true);
    try {
      if (mode === 'signin') {
        const data = await post('/api/auth/login', { email, password });
        saveSession(data.access_token, data.user);
        router.push('/');
      } else {
        const data = await post('/api/auth/register', { email, password, full_name: fullName, department });
        setMode('signin');
        setPassword('');
        setNotice(data.message);
      }
    } catch (err: any) {
      setError(err.message);
    }
    setBusy(false);
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2 text-navy"><ShieldCheck className="h-7 w-7" aria-hidden="true" /><span className="text-lg font-bold">Sovereign AI Workbench</span></div>
      <form onSubmit={submit} className="panel space-y-4">
        <h1 className="text-xl">{mode === 'signin' ? 'Sign in' : 'Request an account'}</h1>
        {mode === 'register' && <p className="text-sm text-slate-600">An administrator checks each request and assigns your role. You can sign in after that.</p>}
        {notice && <Notice tone="good">{notice}</Notice>}
        {error && <Notice tone="bad">{error}</Notice>}
        {mode === 'register' && <>
          <Field label="Full name"><input className="input" name="name" autoComplete="name" required value={fullName} onChange={(e) => setFullName(e.target.value)} /></Field>
          <Field label="Department" hint="It decides which documents you can read."><input className="input" name="department" autoComplete="organization-title" required value={department} onChange={(e) => setDepartment(e.target.value)} /></Field>
        </>}
        <Field label="Work email"><input className="input" type="email" name="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Password" hint={mode === 'register' ? 'At least 12 characters' : undefined}>
          <input className="input" type="password" name="password" autoComplete={mode === 'signin' ? 'current-password' : 'new-password'} minLength={mode === 'register' ? 12 : undefined} required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <button type="submit" className="btn btn-primary w-full" disabled={busy}>{busy ? 'Please wait…' : mode === 'signin' ? 'Sign in' : 'Send request'}</button>
      </form>
      <p className="text-center text-sm">
        {mode === 'signin' ? 'No account yet? ' : 'Already approved? '}
        <button className="link" onClick={() => switchTo(mode === 'signin' ? 'register' : 'signin')}>{mode === 'signin' ? 'Request an account' : 'Sign in'}</button>
      </p>
      <div className="panel space-y-2 border-slate-200 bg-slate-50/80 text-xs text-slate-600">
        <p className="font-semibold text-slate-800">On-premise deployment notice</p>
        <p>
          Sovereign AI Workbench has no hardcoded public credentials. Accounts are created inside your own deployment using:
        </p>
        <code className="block rounded bg-slate-900 px-2.5 py-1.5 font-mono text-[11px] text-slate-100">
          docker compose exec backend python -m app.create_admin you@company.com
        </code>
        <p>
          This hosted URL previews the frontend UI. Full authentication, document indexing, Qdrant search, and local Ollama answers require the FastAPI backend.
        </p>
      </div>
    </div>
  );
}
