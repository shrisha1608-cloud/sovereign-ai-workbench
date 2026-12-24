import React from 'react';

export type Citation = { number: number; kind: string; title: string; section?: string | null; excerpt: string };

/** The passages behind an answer, each of which opens to show the exact text. */
export default function Citations({ items, label = 'Sources' }: { items: Citation[]; label?: string }) {
  if (items.length === 0) return null;
  return (
    <div className="space-y-1">
      <h3 className="text-xs">{label}</h3>
      <ul className="space-y-1">{items.map((c) => (
        <li key={c.number}>
          <details className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm">
            <summary className="cursor-pointer font-semibold text-navy" style={{ overflowWrap: 'anywhere' }}>[{c.number}] {c.title}</summary>
            <p className="mt-2 whitespace-pre-wrap text-slate-700" style={{ overflowWrap: 'anywhere' }}>{c.excerpt}</p>
          </details>
        </li>))}
      </ul>
    </div>
  );
}
