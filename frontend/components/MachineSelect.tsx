'use client';

import React from 'react';
import Link from 'next/link';
import { Async, Empty, Field } from '@/components/ui';
import { useApi } from '@/utils/useApi';

export default function MachineSelect({ value, onChange, optional = false }: { value: string; onChange: (code: string) => void; optional?: boolean }) {
  const machines = useApi<any[]>('/api/machines');
  return (
    <Async state={machines}>{(list) => list.length === 0
      ? <Empty>No machines are registered yet. <Link className="link" href="/machines">Register one</Link> first.</Empty>
      : <Field label="Machine"><select className="input" required={!optional} value={value} onChange={(e) => onChange(e.target.value)}>
          <option value="">{optional ? 'No machine' : 'Choose a machine'}</option>
          {list.map((m) => <option key={m.id} value={m.machine_code}>{m.machine_code}: {m.name}</option>)}
        </select></Field>}</Async>
  );
}
