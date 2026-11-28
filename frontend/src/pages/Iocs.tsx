import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../lib/api'
import type { Ioc, IocReputation } from '../lib/types'
import { Card, Field, PageHeader, Pill, Status, formatDate } from '../components/ui'

export default function Iocs() {
  const [items, setItems] = useState<Ioc[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [reps, setReps] = useState<IocReputation[] | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [type, setType] = useState('ip')
  const [value, setValue] = useState('')
  const [severity, setSeverity] = useState('MEDIUM')
  const [busy, setBusy] = useState(false)

  function load() { api.get<Ioc[]>('/iocs/?limit=100').then(setItems).catch((e) => setError(e.message)) }
  useEffect(load, [])

  async function create(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(null)
    try { await api.post('/iocs/', { type, value, severity, confidence: 0.5 }); setValue(''); load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setBusy(false) }
  }
  async function enrich(id: string) {
    try { await api.post(`/iocs/${id}/enrich`); viewReputation(id) } catch (e) { setError(e instanceof Error ? e.message : 'Enrich failed') }
  }
  async function viewReputation(id: string) {
    setSelected(id)
    try { setReps(await api.get<IocReputation[]>(`/iocs/${id}/reputation`)) } catch { setReps([]) }
  }

  if (!items && !error) return <Status loading />
  return (
    <div>
      <PageHeader title="Indicators of Compromise" />
      <Card title="Add IOC">
        <form onSubmit={create} className="form-grid form-inline">
          <Field label="Type"><select value={type} onChange={(e) => setType(e.target.value)}>{['ip','domain','url','hash','email'].map(t => <option key={t} value={t}>{t}</option>)}</select></Field>
          <Field label="Value"><input value={value} onChange={(e) => setValue(e.target.value)} required /></Field>
          <Field label="Severity"><select value={severity} onChange={(e) => setSeverity(e.target.value)}>{['LOW','MEDIUM','HIGH','CRITICAL'].map(s => <option key={s} value={s}>{s}</option>)}</select></Field>
          <div style={{alignSelf:'end'}}><button type="submit" disabled={busy}>{busy?'Adding…':'Add'}</button></div>
        </form>
        <p className="muted small">Note: current enrichment is simulated/stubbed (not live VirusTotal/Shodan); treat verdicts as non-authoritative.</p>
      </Card>
      {error && <p className="error">{error}</p>}
      <Card>
        {!items || items.length === 0 ? <p className="muted">No IOCs.</p> : (
          <table><thead><tr><th>Type</th><th>Value</th><th>Severity</th><th>Confidence</th><th>Source</th><th>Last Seen</th><th>Actions</th></tr></thead>
          <tbody>{items.map(i => (<tr key={i.id}><td>{i.type}</td><td className="mono">{i.value}</td><td><Pill value={i.severity} /></td><td>{i.confidence}</td><td>{i.source||'—'}</td><td>{formatDate(i.last_seen)}</td><td><button className="btn-secondary" onClick={() => enrich(i.id)}>Enrich</button> <button className="btn-secondary" onClick={() => viewReputation(i.id)}>Rep</button></td></tr>))}</tbody></table>
        )}
      </Card>
      {selected && reps && (
        <Card title={`Reputation records (${reps.length})`}>
          {reps.length === 0 ? <p className="muted">No reputation records.</p> : (
            <table><thead><tr><th>Provider</th><th>Score</th><th>Verdict</th><th>Checked</th></tr></thead>
            <tbody>{reps.map(r => (<tr key={r.id}><td>{r.provider}</td><td>{r.score}</td><td><Pill value={r.verdict} /></td><td>{formatDate(r.last_checked)}</td></tr>))}</tbody></table>
          )}
        </Card>
      )}
    </div>
  )
}
