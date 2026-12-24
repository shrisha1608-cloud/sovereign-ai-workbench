'use client';

import React, { useEffect, useId, useRef } from 'react';
import { ApiState } from '@/utils/useApi';

export function PageHeader({ title, lead, children }: { title: string; lead?: string; children?: React.ReactNode }) {
  return (
    <header className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-2xl">{title}</h1>
        {lead && <p className="mt-1 max-w-3xl text-sm text-slate-600">{lead}</p>}
      </div>
      {children && <div className="flex shrink-0 flex-wrap gap-2">{children}</div>}
    </header>
  );
}

export function Panel({ title, action, children }: { title?: string; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="panel min-w-0 space-y-3">
      {title && <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-base">{title}</h2>{action}</div>}
      {children}
    </section>
  );
}

const TONES = {
  good: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  warn: 'bg-amber-50 text-amber-900 border-amber-300',
  bad: 'bg-rose-50 text-rose-800 border-rose-200',
  info: 'bg-blue-50 text-blue-800 border-blue-200',
  plain: 'bg-slate-100 text-slate-700 border-slate-200',
};
export type Tone = keyof typeof TONES;

const TONE_OF: Record<string, Tone> = {
  NORMAL: 'good', INDEXED: 'good', SUCCESS: 'good', DONE: 'good', APPROVED: 'good', CLOSED: 'good', ACTIVE: 'good',
  WARNING: 'warn', PENDING: 'warn', QUEUED: 'warn', PROCESSING: 'warn', OPEN: 'warn', HIGH: 'warn', RESTRICTED: 'warn', ANOMALY: 'warn',
  CRITICAL: 'bad', FAILED: 'bad', REJECTED: 'bad', URGENT: 'bad', CONFIDENTIAL: 'bad',
  INTERNAL: 'info', IN_PROGRESS: 'info',
};

/** A short status word. Always text, never colour alone. */
export function Badge({ children, tone }: { children: string; tone?: Tone }) {
  return <span className={`inline-block whitespace-nowrap rounded border px-2 py-0.5 text-xs font-semibold ${TONES[tone ?? TONE_OF[children] ?? 'plain']}`}>{children.replace(/_/g, ' ')}</span>;
}

export function Notice({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return <div role={tone === 'bad' ? 'alert' : 'status'} className={`rounded-lg border p-3 text-sm ${TONES[tone]}`} style={{ overflowWrap: 'anywhere' }}>{children}</div>;
}

export function Loading({ children = 'Loading…' }: { children?: string }) {
  return <p role="status" className="py-4 text-sm text-slate-600">{children}</p>;
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="rounded-lg border border-dashed border-slate-300 p-5 text-center text-sm text-slate-600">{children}</p>;
}

/** Shows the loading or error state of a request, and its children once there is data. */
export function Async<T>({ state, children }: { state: ApiState<T>; children: (data: T) => React.ReactNode }) {
  if (state.error) {
    return (
      <Notice tone="bad">
        <p>{state.error}</p>
        <button className="btn btn-secondary mt-2" onClick={state.reload}>Try again</button>
      </Notice>
    );
  }
  if (state.data === null) return <Loading />;
  return <>{children(state.data)}</>;
}

/** A label tied to the one control inside it. */
export function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactElement<any> }) {
  const id = useId();
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-semibold text-slate-700">{label}</label>
      {React.cloneElement(children, { id, 'aria-describedby': hint ? `${id}-hint` : undefined })}
      {hint && <p id={`${id}-hint`} className="text-xs text-slate-600">{hint}</p>}
    </div>
  );
}

/** A native modal dialog: traps focus, closes with Escape, gives focus back. */
export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    ref.current?.showModal();
    return () => before?.focus();
  }, []);
  return (
    <dialog ref={ref} aria-labelledby={id} onCancel={(e) => { e.preventDefault(); onClose(); }} className="w-[calc(100%-2rem)] max-w-lg rounded-xl p-5 text-slate-800 backdrop:bg-slate-900/50">
      <h2 id={id} className="text-lg">{title}</h2>
      <div className="mt-3 space-y-4">{children}</div>
    </dialog>
  );
}

/** A button that opens the file picker and works with the keyboard. */
export function FileButton({ label, accept, disabled, onFile, variant = 'primary' }: {
  label: string; accept: string; disabled?: boolean; onFile: (file: File) => void; variant?: 'primary' | 'secondary';
}) {
  const ref = useRef<HTMLInputElement>(null);
  return (
    <>
      <input ref={ref} type="file" accept={accept} className="hidden" aria-label={label} tabIndex={-1}
        onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ''; if (file) onFile(file); }} />
      <button type="button" className={`btn btn-${variant}`} disabled={disabled} onClick={() => ref.current?.click()}>{label}</button>
    </>
  );
}
