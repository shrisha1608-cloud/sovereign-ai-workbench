'use client';

import React, { useEffect, useState } from 'react';
import { Loading, Notice, Panel } from '@/components/ui';
import { apiFetch, getUser, readJson } from '@/utils/session';

const ROLES = ['VIEWER', 'OPERATOR', 'INSPECTOR', 'ENGINEER', 'MANAGER', 'ADMIN'];
type Row = { id: string; email: string; full_name: string; role: string; department: string; is_active: boolean };

/** Administrators approve new accounts here and set each person's role and department. */
export default function UserAdmin() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [savingId, setSavingId] = useState('');
  const me = getUser()?.id;

  useEffect(() => {
    apiFetch('/api/users').then(readJson).then(setRows).catch((err) => setError(err.message));
  }, []);

  const edit = (id: string, change: Partial<Row>) =>
    setRows((prev) => prev!.map((r) => (r.id === id ? { ...r, ...change } : r)));

  const save = async (row: Row, is_active: boolean) => {
    setSavingId(row.id);
    setError('');
    setNotice('');
    try {
      const saved = await readJson(await apiFetch(`/api/users/${row.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role: row.role, department: row.department, is_active })
      }));
      edit(row.id, saved);
      setNotice(`${saved.email} saved: ${saved.is_active ? `active, ${saved.role}, ${saved.department}` : 'cannot sign in'}.`);
    } catch (err: any) {
      setError(`${row.email}: ${err.message}`);
    }
    setSavingId('');
  };

  return (
    <Panel title="User accounts">
      <p className="text-sm text-slate-600">New accounts cannot sign in until you approve them. Check the department first: it decides which documents a person can read.</p>
      {error && <Notice tone="bad">{error}</Notice>}
      {notice && <Notice tone="good">{notice}</Notice>}
      {!rows && !error && <Loading>Loading accounts…</Loading>}
      {rows && (
        <div className="overflow-x-auto">
          <table className="table min-w-[720px]">
            <thead><tr>
              {['Person', 'Department', 'Role', 'Status', 'Action'].map((h) => <th key={h} scope="col">{h}</th>)}
            </tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td><div className="font-bold text-navy">{r.full_name}</div><div className="text-xs text-slate-600">{r.email}</div></td>
                  <td><input aria-label={`Department of ${r.email}`} className="input min-w-[130px]" value={r.department} onChange={(e) => edit(r.id, { department: e.target.value })} /></td>
                  <td>
                    <select aria-label={`Role of ${r.email}`} className="input min-w-[130px]" value={r.role} disabled={r.id === me} onChange={(e) => edit(r.id, { role: e.target.value })}>
                      {ROLES.map((role) => <option key={role}>{role}</option>)}
                    </select>
                  </td>
                  <td className="font-semibold">{r.is_active ? 'Active' : 'Cannot sign in'}</td>
                  <td className="space-x-2 whitespace-nowrap">
                    <button className="btn btn-primary" disabled={savingId === r.id || !r.department.trim()} aria-label={`${r.is_active ? 'Save' : 'Approve'} ${r.email}`} onClick={() => save(r, true)}>{r.is_active ? 'Save' : 'Approve'}</button>
                    {r.is_active && r.id !== me && <button className="btn btn-danger" disabled={savingId === r.id} aria-label={`Deactivate ${r.email}`} onClick={() => save(r, false)}>Deactivate</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
