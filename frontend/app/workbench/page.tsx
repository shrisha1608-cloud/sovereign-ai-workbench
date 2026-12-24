'use client';

import React, { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import Citations, { Citation } from '@/components/Citations';
import ProposeWork from '@/components/ProposeWork';
import { Async, Badge, Empty, Field, FileButton, Loading, Notice, PageHeader } from '@/components/ui';
import { formatTime } from '@/utils/format';
import { apiFetch, readJson } from '@/utils/session';
import { streamAnswer } from '@/utils/chatStream';
import { uploadDocument, waitUntilIndexed } from '@/utils/uploadDocument';
import { useApi } from '@/utils/useApi';

type ToolUse = { name: string; arguments: Record<string, string>; status: string; summary: string; sources: number[] };
type ChatMessage = { trace?: ToolUse[]; id: string; sender: string; content: string; status?: string; citations?: Citation[]; model?: string; error?: string };

const TOOL_LABELS: Record<string, string> = {
  search_documents: 'Searched documents', get_machine: 'Looked up machine', get_work_history: 'Read work history',
  get_inspections: 'Read inspections', get_sensor_data: 'Read sensor data',
};

const STATUS: Record<string, { label: string; tone: 'good' | 'warn' | 'plain' }> = {
  answered: { label: 'Has sources', tone: 'good' },
  unverified: { label: 'No source given: check before use', tone: 'warn' },
  insufficient: { label: 'Not enough information', tone: 'plain' },
};

export default function Workbench() {
  const agents = useApi<any[]>('/api/chat/agents');
  const conversations = useApi<any[]>('/api/chat/conversations');
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [query, setQuery] = useState('');
  const [mode, setMode] = useState('documents');
  const [agent, setAgent] = useState('engineering');
  const [files, setFiles] = useState<{ id: string; filename: string }[]>([]);
  const [uploading, setUploading] = useState('');
  const [progress, setProgress] = useState('');
  const [error, setError] = useState('');
  const abort = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const busy = progress !== '';

  useEffect(() => () => abort.current?.abort(), []);
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }); }, [messages, progress]);

  const patchLast = (change: (m: ChatMessage) => ChatMessage) =>
    setMessages((all) => [...all.slice(0, -1), change(all[all.length - 1])]);

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = query.trim();
    if (!text || busy || uploading) return;
    setQuery('');
    setError('');
    setProgress('Sending your question');
    setMessages((all) => [...all, { id: `q${all.length}`, sender: 'user', content: text }, { id: `a${all.length}`, sender: 'assistant', content: '' }]);
    abort.current = new AbortController();
    try {
      await streamAnswer({ query: text, conversation_id: conversationId, agent, mode, document_ids: files.map((f) => f.id) }, (event) => {
        if (event.type === 'status') setProgress(event.message);
        if (event.type === 'text') { setProgress('Writing the answer'); patchLast((m) => ({ ...m, content: m.content + event.text })); }
        if (event.type === 'discard') patchLast((m) => ({ ...m, content: '' }));
        if (event.type === 'tool') { setProgress('Looking things up'); patchLast((m) => ({ ...m, trace: [...(m.trace ?? []), event as any] })); }
        if (event.type === 'done') { setConversationId(event.conversation_id); patchLast((m) => ({ ...m, ...event, id: m.id, content: event.answer } as ChatMessage)); }
        if (event.type === 'error') { setConversationId(event.conversation_id); patchLast((m) => ({ ...m, content: '', error: event.message })); }
      }, abort.current.signal);
      conversations.reload();
    } catch (err: any) {
      const stopped = abort.current?.signal.aborted;
      patchLast((m) => ({ ...m, error: stopped ? 'You stopped this answer. The text above is incomplete.' : err.message }));
    }
    setProgress('');
  };

  const open = async (id: string) => {
    setError('');
    try {
      const data = await readJson(await apiFetch(`/api/chat/conversations/${id}`));
      setMessages(data.messages.map((m: any) => ({ id: m.id, sender: m.sender, content: m.content, ...(m.metadata ?? {}) })));
      setConversationId(id);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const attach = async (file: File) => {
    setUploading(file.name);
    setError('');
    try {
      const doc = await waitUntilIndexed((await uploadDocument(file)).id);
      setFiles((all) => [...all, doc]);
    } catch (err: any) {
      setError(`${file.name}: ${err.message}`);
    }
    setUploading('');
  };

  return (
    <>
      <PageHeader title="AI workbench" lead="Answers come from your local model and only use documents you can read.">
        <button className="btn btn-secondary" disabled={busy} onClick={() => { setConversationId(null); setMessages([]); setFiles([]); setError(''); }}>New conversation</button>
      </PageHeader>
      <div className="grid gap-4 lg:grid-cols-[1fr_260px]">
        <section aria-label="Conversation" className="panel min-w-0 space-y-4">
          {messages.length === 0 && <Empty>Ask about a limit, a procedure or a fault. Upload a manual on the Documents page first if you have none.</Empty>}
          <ul className="space-y-4">{messages.map((m) => (
            <li key={m.id} className={m.sender === 'user' ? 'ml-auto max-w-[85%] rounded-xl bg-navy p-3 text-white' : 'max-w-full space-y-3 rounded-xl bg-slate-50 p-3 sm:max-w-[92%]'}>
              <span className="sr-only">{m.sender === 'user' ? 'You:' : 'Assistant:'}</span>
              {m.trace && m.trace.length > 0 && (
                <div className="text-sm"><h3 className="text-xs">What the model looked up</h3>
                  <ol className="mt-1 list-decimal space-y-1 pl-5">{m.trace.map((t, i) => (
                    <li key={i} style={{ overflowWrap: 'anywhere' }}>{TOOL_LABELS[t.name] ?? `Unknown tool ${t.name}`}: {Object.values(t.arguments).map(String).join(', ')} <span className={t.status === 'FAILED' ? 'text-rose-700' : 'text-slate-600'}>({t.status === 'FAILED' ? `failed: ${t.summary}` : t.sources.length ? `sources ${t.sources.map((n) => `[${n}]`).join(' ')}` : t.summary})</span></li>))}
                  </ol></div>)}
              {m.content && <p className="whitespace-pre-wrap text-sm leading-6" style={{ overflowWrap: 'anywhere' }}>{m.content}</p>}
              {m.error && <Notice tone="bad">{m.error}</Notice>}
              {m.status && <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600"><Badge tone={STATUS[m.status].tone}>{STATUS[m.status].label}</Badge>{m.model && <span>Model: {m.model}</span>}</div>}
              {m.citations && <Citations items={m.citations} />}
              {m.status === 'answered' && <ProposeWork source="CHAT" description={`AI answer (not confirmed): ${m.content}`} />}
            </li>))}
          </ul>
          {busy && <div className="flex items-center justify-between gap-3"><Loading>{`${progress}…`}</Loading><button type="button" className="btn btn-secondary" onClick={() => abort.current?.abort()}>Stop</button></div>}
          <div ref={end} />
          {error && <Notice tone="bad">{error}</Notice>}
          <form onSubmit={send} className="space-y-3 border-t border-slate-200 pt-4">
            {files.length > 0 && (
              <div className="text-sm"><p className="text-slate-600">Only these documents are searched:</p>
                <ul className="mt-1 flex flex-wrap gap-2">{files.map((f) => (
                  <li key={f.id} className="flex max-w-full items-center gap-1 rounded-lg border border-slate-300 py-1 pl-2"><span className="truncate" title={f.filename}>{f.filename}</span>
                    <button type="button" className="p-1.5" aria-label={`Remove ${f.filename}`} onClick={() => setFiles((all) => all.filter((x) => x.id !== f.id))}><X className="h-4 w-4" aria-hidden="true" /></button></li>))}
                </ul>
              </div>)}
            {uploading && <Loading>{`Uploading and indexing ${uploading}…`}</Loading>}
            <Field label="Your question"><textarea className="input" rows={3} maxLength={4000} value={query} onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }} /></Field>
            <div className="flex flex-wrap items-end gap-3">
              <div className="min-w-[200px] flex-1"><Field label="Assistant"><select className="input" value={agent} onChange={(e) => setAgent(e.target.value)}>
                {(agents.data ?? [{ id: 'engineering', name: 'Engineering Assistant' }]).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
              </select></Field></div>
              <div className="min-w-[200px] flex-1"><Field label="How to find sources"><select className="input" value={mode} onChange={(e) => setMode(e.target.value)}>
                <option value="documents">Search documents once</option><option value="agent">Let the model choose (needs tool support)</option>
              </select></Field></div>
              <FileButton variant="secondary" label="Attach a document" accept=".pdf,.docx,.txt,.csv,.xlsx,.png,.jpg,.jpeg" disabled={!!uploading || busy} onFile={attach} />
              <button className="btn btn-primary" disabled={busy || !!uploading || !query.trim()}>Ask</button>
            </div>
          </form>
        </section>
        <aside aria-label="Earlier conversations" className="panel h-fit space-y-2">
          <h2 className="text-base">Earlier conversations</h2>
          <Async state={conversations}>{(list) => list.length === 0 ? <Empty>None yet.</Empty> : (
            <ul className="max-h-96 space-y-1 overflow-y-auto">{list.map((c) => (
              <li key={c.id}><button disabled={busy} aria-current={c.id === conversationId ? 'true' : undefined} onClick={() => open(c.id)} className={`w-full rounded-lg px-2 py-2 text-left text-sm ${c.id === conversationId ? 'bg-blue-50' : 'hover:bg-slate-100'}`}>
                <span className="block truncate font-medium text-navy" title={c.title}>{c.title}</span><span className="text-xs text-slate-600">{formatTime(c.created_at)}</span></button></li>))}
            </ul>)}</Async>
        </aside>
      </div>
    </>
  );
}
