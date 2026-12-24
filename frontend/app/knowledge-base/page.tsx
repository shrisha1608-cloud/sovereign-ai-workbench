'use client';

import React, { useState } from 'react';
import { Async, Badge, Empty, Field, PageHeader, Panel } from '@/components/ui';
import { useApi } from '@/utils/useApi';

export default function SearchPage() {
  const [text, setText] = useState('');
  const [query, setQuery] = useState('');
  const state = useApi(query ? `/api/search?top_k=10&q=${encodeURIComponent(query)}` : null);
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (text.trim() === query) state.reload(); else setQuery(text.trim());
  };
  return (
    <>
      <PageHeader title="Search" lead="Finds passages by meaning in the documents you can read. It works without a language model." />
      <Panel>
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <div className="min-w-[220px] flex-1"><Field label="What are you looking for?"><input className="input" type="search" required maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} /></Field></div>
          <button className="btn btn-primary">Search</button>
        </form>
      </Panel>
      {query && <Async state={state}>{(d) => d.results.length === 0 ? <Empty>There are no indexed documents you can read.</Empty> : (
        <section aria-label="Results" className="space-y-3">
          <p role="status" className="text-sm text-slate-600">The {d.total_results} closest passages, best first. A low match means it is probably not about your question.</p>
          <ol className="space-y-3">{d.results.map((r: any) => (
            <li key={r.chunk_id} className="panel space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="min-w-0 text-sm" style={{ overflowWrap: 'anywhere' }}>{r.filename}, page {r.page}</h2>
                <div className="flex items-center gap-2"><Badge>{r.security_classification}</Badge><span className="text-xs text-slate-600">Match {r.score.toFixed(2)}</span></div></div>
              <p className="whitespace-pre-wrap text-sm" style={{ overflowWrap: 'anywhere' }}>{r.content}</p>
            </li>))}
          </ol>
        </section>)}</Async>}
    </>
  );
}
