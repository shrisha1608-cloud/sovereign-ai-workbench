'use client';

import React from 'react';
import Link from 'next/link';
import { Async, Badge, Empty, PageHeader, Panel } from '@/components/ui';
import { formatTime } from '@/utils/format';
import { useApi } from '@/utils/useApi';

export default function Security() {
  const state = useApi('/api/security/status');
  return (
    <>
      <PageHeader title="Security" lead="Counted from the accounts and the audit log." />
      <Async state={state}>{(d) => (
        <>
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {[['Failed logins, 24 hours', d.failed_logins_24h], ['Active accounts', d.active_accounts], ['Administrators', d.administrators], ['Waiting or disabled', d.accounts_waiting_or_disabled]].map(([label, value]) => (
              <div key={label} className="panel"><dt className="text-sm text-slate-600">{label}</dt><dd className="mt-1 text-2xl font-bold text-navy">{value}</dd></div>))}
          </dl>
          <Panel title="Failed logins in the last 24 hours" action={<Link className="link text-sm" href="/settings">Manage accounts</Link>}>
            {d.accounts_with_failures.length === 0 ? <Empty>No failed logins.</Empty> : (
              <div className="overflow-x-auto"><table className="table">
                <thead><tr><th scope="col">Email</th><th scope="col">Failures</th><th scope="col">Last</th><th scope="col">State</th></tr></thead>
                <tbody>{d.accounts_with_failures.map((a: any) => <tr key={a.email}><td>{a.email}</td><td>{a.failures}</td><td>{formatTime(a.last_failure)}</td><td>{a.locked ? <Badge tone="bad">Locked now</Badge> : <Badge>Not locked</Badge>}</td></tr>)}</tbody>
              </table></div>)}
          </Panel>
          <Panel title="Configuration to watch">
            <ul className="space-y-2 text-sm">{[
              ['External services', d.settings.external_apis_allowed, 'Prompts could leave the network. Set ALLOW_EXTERNAL_APIS=false.'],
              ['Demo mode', d.settings.demo_mode, 'Administrators can load sample machines. Set DEMO_MODE=false in production.'],
              ['Debug mode', d.settings.debug, 'The API description is public. Set DEBUG=false in production.'],
            ].map(([name, on, advice]: any) => <li key={name} className="flex flex-wrap items-center gap-2"><span className="font-semibold text-navy">{name}</span><Badge tone={on ? 'warn' : 'good'}>{on ? 'On' : 'Off'}</Badge>{on && <span className="text-slate-600">{advice}</span>}</li>)}</ul>
          </Panel>
        </>
      )}</Async>
    </>
  );
}
