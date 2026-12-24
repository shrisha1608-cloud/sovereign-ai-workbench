'use client';

import React, { useState } from 'react';
import MachineSelect from '@/components/MachineSelect';
import ProposeWork from '@/components/ProposeWork';
import SeriesChart from '@/components/SeriesChart';
import { Async, Badge, Dialog, Empty, FileButton, Loading, Notice, PageHeader, Panel } from '@/components/ui';
import { formatTime } from '@/utils/format';
import { apiFetch, getUser, readJson } from '@/utils/session';
import { useApi } from '@/utils/useApi';

const KIND: Record<string, string> = { OUT_OF_RANGE: 'Far outside the normal range', SHIFTED: 'Average has shifted' };

export default function SensorData() {
  const datasets = useApi<any[]>('/api/data/datasets');
  const [machine, setMachine] = useState('');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [openId, setOpenId] = useState<string | null>(null);

  const upload = async (file: File) => {
    setBusy(file.name);
    setError('');
    setOpenId(null);
    try {
      const form = new FormData();
      form.append('file', file);
      form.append('machine_code', machine);
      setOpenId((await readJson(await apiFetch('/api/data/upload', { method: 'POST', body: form }))).dataset_id);
      datasets.reload();
    } catch (err: any) {
      setError(`${file.name}: ${err.message}`);
    }
    setBusy('');
  };

  return (
    <>
      <PageHeader title="Sensor data" lead="Readings are compared with a recording of the same machine that a person marked as healthy." />
      <Panel title="Upload">
        <p className="text-sm text-slate-600">A CSV file with a header row, one row per reading, and the time in the first column.</p>
        <div className="max-w-md"><MachineSelect optional value={machine} onChange={setMachine} /></div>
        <FileButton label="Choose a CSV file" accept=".csv" disabled={!!busy} onFile={upload} />
        {busy && <Loading>{`Reading ${busy}…`}</Loading>}
        {error && <Notice tone="bad">{error}</Notice>}
      </Panel>
      {openId && <Dataset key={openId} id={openId} onChanged={datasets.reload} />}
      <Panel title="Uploaded files">
        <Async state={datasets}>{(list) => list.length === 0 ? <Empty>No sensor files yet.</Empty> : (
          <ul className="divide-y divide-slate-100 text-sm">{list.map((d) => (
            <li key={d.dataset_id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <div className="min-w-0"><button className="link block max-w-full truncate text-left" title={d.filename} onClick={() => setOpenId(d.dataset_id)}>{d.filename}</button>
                <span className="text-xs text-slate-600">{d.machine_code ?? 'No machine'}, {d.record_count} rows, {formatTime(d.uploaded_at)}</span></div>
              <Badge>{d.status}</Badge>
            </li>))}
          </ul>)}</Async>
      </Panel>
    </>
  );
}

function Dataset({ id, onChanged }: { id: string; onChanged: () => void }) {
  const state = useApi(`/api/data/datasets/${id}`);
  const [confirming, setConfirming] = useState(false);
  const mayDecide = ['ENGINEER', 'MANAGER', 'ADMIN'].includes(getUser()?.role ?? '');
  return (
    <Async state={state}>{(d) => (
      <Panel title={`${d.filename}: ${d.record_count} rows`}>
        {!d.machine_code ? <Notice tone="info">Not checked. Upload the file for a machine to compare it.</Notice>
          : !d.baseline ? <Notice tone="info">Not checked: {d.machine_code} has no baseline yet. If this recording shows the machine in good condition, mark it as healthy.</Notice>
          : d.anomalies.length === 0 ? <Notice tone="good">No anomaly compared with the healthy recording of {d.machine_code}.</Notice>
          : <>
              <Notice tone="warn">{d.anomalies.length} anomaly(ies) compared with the healthy recording of {d.machine_code}.</Notice>
              <div className="overflow-x-auto"><table className="table">
                <thead><tr><th scope="col">Column</th><th scope="col">From</th><th scope="col">To</th><th scope="col">What</th><th scope="col">Peak</th><th scope="col">Normal</th></tr></thead>
                <tbody>{d.anomalies.map((a: any, i: number) => <tr key={i}><td className="font-semibold text-navy">{a.metric}</td><td>{a.start}</td><td>{a.end}</td><td>{KIND[a.kind]}</td><td>{a.peak}</td><td>{d.baseline.metrics[a.metric].center}</td></tr>)}</tbody>
              </table></div>
              <ProposeWork source="ANOMALY" machine={d.machine_code} title={`Check ${d.anomalies[0].metric}`} description={d.anomalies.map((a: any) => `${a.metric}: ${KIND[a.kind].toLowerCase()} from ${a.start} to ${a.end}, peak ${a.peak} (normal ${d.baseline.metrics[a.metric].center})`).join('\n')} />
            </>}
        {d.machine_code && mayDecide && d.baseline?.dataset_id !== d.dataset_id && <button className="btn btn-secondary" onClick={() => setConfirming(true)}>Mark as healthy</button>}
        {d.baseline?.dataset_id === d.dataset_id && <p className="text-sm text-slate-600">This recording is the baseline of {d.machine_code}.</p>}
        {Object.keys(d.statistics).length === 0 ? <Empty>This file has no numeric columns after the first one.</Empty> : (
          <>
            <SeriesChart rows={d.chart_data} xKey={d.columns[0]} series={Object.keys(d.statistics)} />
            <div className="overflow-x-auto"><table className="table">
              <thead><tr><th scope="col">Column</th><th scope="col">Lowest</th><th scope="col">Average</th><th scope="col">Highest</th><th scope="col">Spread (std)</th></tr></thead>
              <tbody>{Object.entries<any>(d.statistics).map(([name, s]) => <tr key={name}><td className="font-semibold text-navy">{name}</td><td>{s.min}</td><td>{s.mean}</td><td>{s.max}</td><td>{s.std}</td></tr>)}</tbody>
            </table></div>
          </>)}
        {confirming && <ConfirmBaseline dataset={d} onClose={() => setConfirming(false)} onSaved={() => { setConfirming(false); state.reload(); onChanged(); }} />}
      </Panel>)}</Async>
  );
}

function ConfirmBaseline({ dataset, onClose, onSaved }: { dataset: any; onClose: () => void; onSaved: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const save = async () => {
    setBusy(true);
    try {
      await readJson(await apiFetch(`/api/machines/${encodeURIComponent(dataset.machine_code)}/baseline`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dataset_id: dataset.dataset_id })
      }));
      onSaved();
    } catch (err: any) {
      setError(err.message);
      setBusy(false);
    }
  };
  return (
    <Dialog title={`Is ${dataset.machine_code} healthy in this recording?`} onClose={onClose}>
      <p className="text-sm">All data of this machine is then compared with it. If the machine already had a fault, later alarms will be missing.{dataset.baseline && ' It replaces the current baseline.'}</p>
      {error && <Notice tone="bad">{error}</Notice>}
      <div className="flex gap-2"><button className="btn btn-primary" disabled={busy} onClick={save}>{busy ? 'Checking…' : 'Yes, use as baseline'}</button><button className="btn btn-secondary" onClick={onClose}>Cancel</button></div>
    </Dialog>
  );
}
