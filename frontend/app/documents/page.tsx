'use client';

import React, { useEffect, useState } from 'react';
import { Async, Badge, Dialog, Empty, Field, FileButton, Loading, Notice, PageHeader, Panel } from '@/components/ui';
import { formatBytes, formatTime } from '@/utils/format';
import { apiFetch, readJson } from '@/utils/session';
import { uploadDocument } from '@/utils/uploadDocument';
import { useApi } from '@/utils/useApi';

export default function Documents() {
  const state = useApi<any[]>('/api/documents');
  const [term, setTerm] = useState('');
  const [classification, setClassification] = useState('CONFIDENTIAL');
  const [uploading, setUploading] = useState('');
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [selected, setSelected] = useState<any>(null);
  const [deleting, setDeleting] = useState<any>(null);

  // Follow the background indexing for as long as something is waiting
  const waiting = state.data?.some((d) => d.status === 'QUEUED' || d.status === 'PROCESSING');
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(state.reload, 2000);
    return () => clearInterval(timer);
  }, [waiting, state.reload]);

  const retry = async (doc: any) => {
    setNotice(null);
    try {
      await readJson(await apiFetch(`/api/documents/${doc.id}/retry`, { method: 'POST' }));
    } catch (err: any) {
      setNotice({ ok: false, text: `${doc.filename}: ${err.message}` });
    }
    state.reload();
  };

  const upload = async (file: File) => {
    setUploading(file.name);
    setNotice(null);
    try {
      const doc = await uploadDocument(file, classification);
      setNotice({ ok: true, text: `${doc.filename} was uploaded. It can be searched as soon as the list shows INDEXED.` });
    } catch (err: any) {
      setNotice({ ok: false, text: `${file.name}: ${err.message}` });
    }
    setUploading('');
    state.reload();
  };

  const download = async (doc: any) => {
    try {
      const res = await apiFetch(`/api/documents/${doc.id}/file`);
      if (!res.ok) await readJson(res);
      const url = URL.createObjectURL(await res.blob());
      const link = Object.assign(document.createElement('a'), { href: url, download: doc.filename });
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err: any) {
      setNotice({ ok: false, text: `${doc.filename}: ${err.message}` });
    }
  };

  return (
    <>
      <PageHeader title="Documents" lead="Manuals, reports and tables the assistants can use. You see your own, your department's and public ones." />
      <Panel title="Upload">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[220px]"><Field label="Classification of the next upload"><select className="input" value={classification} onChange={(e) => setClassification(e.target.value)}>
            {['PUBLIC', 'INTERNAL', 'RESTRICTED', 'CONFIDENTIAL'].map((c) => <option key={c}>{c}</option>)}</select></Field></div>
          <FileButton label="Choose a file" accept=".pdf,.docx,.txt,.csv,.xlsx,.png,.jpg,.jpeg" disabled={!!uploading} onFile={upload} />
        </div>
        <p className="text-xs text-slate-600">PDF, Word, Excel, CSV, text, PNG or JPG. Scanned pages are read with text recognition.</p>
        {uploading && <Loading>{`Uploading ${uploading}…`}</Loading>}
        {notice && <Notice tone={notice.ok ? 'good' : 'bad'}>{notice.text}</Notice>}
      </Panel>
      <Panel title="Your documents">
        <Field label="Filter by name or department"><input className="input max-w-md" type="search" value={term} onChange={(e) => setTerm(e.target.value)} /></Field>
        <Async state={state}>{(docs) => {
          const shown = docs.filter((d) => `${d.filename} ${d.department}`.toLowerCase().includes(term.toLowerCase()));
          return shown.length === 0 ? <Empty>{term ? `No document matches "${term}".` : 'No documents yet. Choose a file above.'}</Empty> : (
            <ul className="divide-y divide-slate-100">{shown.map((d) => (
              <li key={d.id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <button className="link block max-w-full truncate text-left" title={d.filename} onClick={() => setSelected(d)}>{d.filename}</button>
                  <p className="text-xs text-slate-600">{formatBytes(d.size_bytes)}, {d.department}, {formatTime(d.uploaded_at)}{d.status === 'INDEXED' && `, ${d.chunk_count} passage(s)`}</p>
                  {d.error && <p className="text-xs text-rose-700">{d.error}</p>}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge>{d.security_classification}</Badge><Badge>{d.status}</Badge>
                  <button className="btn btn-secondary px-3" aria-label={`Download ${d.filename}`} onClick={() => download(d)}>Download</button>
                  {d.can_delete && d.status === 'FAILED' && <button className="btn btn-secondary px-3" aria-label={`Try ${d.filename} again`} onClick={() => retry(d)}>Try again</button>}
                  {d.can_delete && <button className="btn btn-danger px-3" aria-label={`Delete ${d.filename}`} onClick={() => setDeleting(d)}>Delete</button>}
                </div>
              </li>))}
            </ul>);
        }}</Async>
      </Panel>
      {selected && <Passages doc={selected} onClose={() => setSelected(null)} />}
      {deleting && <DeleteDialog doc={deleting} onClose={() => setDeleting(null)} onDeleted={() => { setNotice({ ok: true, text: `${deleting.filename} was deleted.` }); setDeleting(null); state.reload(); }} />}
    </>
  );
}

function Passages({ doc, onClose }: { doc: any; onClose: () => void }) {
  const state = useApi<any[]>(`/api/documents/${doc.id}/chunks`);
  return (
    <Dialog title={doc.filename} onClose={onClose}>
      <p className="text-sm text-slate-600">The text that search and the assistants see.</p>
      <Async state={state}>{(chunks) => chunks.length === 0 ? <Empty>This document has no indexed text.</Empty> : (
        <ol tabIndex={0} aria-label="Passages" className="max-h-[50vh] space-y-3 overflow-y-auto">{chunks.slice(0, 50).map((c) => (
          <li key={c.chunk_index} className="rounded-lg bg-slate-50 p-3 text-sm"><p className="text-xs font-semibold text-slate-600">Page {c.page_number}, {c.section_title}</p><p className="mt-1 whitespace-pre-wrap" style={{ overflowWrap: 'anywhere' }}>{c.content}</p></li>))}
          {chunks.length > 50 && <li className="text-sm text-slate-600">{chunks.length - 50} more passage(s) are not shown.</li>}
        </ol>)}</Async>
      <button className="btn btn-secondary" onClick={onClose}>Close</button>
    </Dialog>
  );
}

function DeleteDialog({ doc, onClose, onDeleted }: { doc: any; onClose: () => void; onDeleted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const remove = async () => {
    setBusy(true);
    try {
      await readJson(await apiFetch(`/api/documents/${doc.id}`, { method: 'DELETE' }));
      onDeleted();
    } catch (err: any) {
      setError(err.message);
      setBusy(false);
    }
  };
  return (
    <Dialog title="Delete this document?" onClose={onClose}>
      <p className="text-sm" style={{ overflowWrap: 'anywhere' }}>{doc.filename} and its search entries are removed for everyone. This cannot be undone.</p>
      {error && <Notice tone="bad">{error}</Notice>}
      <div className="flex gap-2"><button className="btn btn-danger" disabled={busy} onClick={remove}>{busy ? 'Deleting…' : 'Delete'}</button><button className="btn btn-secondary" onClick={onClose}>Keep it</button></div>
    </Dialog>
  );
}
