'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Loading, Notice } from '@/components/ui';
import { apiFetch, getToken, readJson, saveSession, SESSION_EVENT } from '@/utils/session';

/** Shows a page only after the server has confirmed the session. */
export default function SessionGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [state, setState] = useState<'checking' | 'ok' | 'error'>('checking');
  const [error, setError] = useState('');

  const check = async () => {
    const token = getToken();
    if (!token) return router.replace('/login');
    setState('checking');
    try {
      const res = await apiFetch('/api/auth/me');
      if (res.status === 401) return; // apiFetch cleared the session, which redirects below
      saveSession(token, await readJson(res));
      setState('ok');
    } catch (err: any) {
      setError(err.message);
      setState('error');
    }
  };

  useEffect(() => {
    check();
    const onChange = () => { if (!getToken()) { setState('checking'); router.replace('/login'); } };
    window.addEventListener(SESSION_EVENT, onChange);
    window.addEventListener('storage', onChange);
    return () => {
      window.removeEventListener(SESSION_EVENT, onChange);
      window.removeEventListener('storage', onChange);
    };
  }, []);

  if (state === 'ok') return <>{children}</>;
  if (state === 'error') {
    return (
      <Notice tone="bad">
        <p>Your session could not be checked. {error}</p>
        <button onClick={check} className="btn btn-secondary mt-2">Try again</button>
      </Notice>
    );
  }
  return <Loading>Checking your session…</Loading>;
}
