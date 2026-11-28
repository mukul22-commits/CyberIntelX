import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import type { Alert, AlertRule } from '../lib/types'
import { Card, PageHeader, Pill, Status, formatDate } from '../components/ui'

export default function Alerts() {
  const [alerts, setAlerts] = useState<Alert[] | null>(null)
  const [rules, setRules] = useState<AlertRule[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  function load() {
    setError(null)
    Promise.all([api.get<Alert[]>('/alerts/?limit=100'), api.get<AlertRule[]>('/alerts/rules')])
      .then(([a, r]) => { setAlerts(a); setRules(r) })
      .catch((e) => setError(e.message))
  }
  useEffect(load, [])

  async function action(id: string, act: 'acknowledge' | 'resolve') {
    try { await api.post(`/alerts/${id}/${act}`); load() } catch (e) { setError(e instanceof Error ? e.message : 'Action failed') }
  }

  if (!alerts && !error) return <Status loading />
  return (
    <div>
      <PageHeader title="Alerts" actions={<button onClick={load}>Refresh</button>} />
      {error && <p className="error">{error}</p>}
      <Card title="Alerts">
        {!alerts || alerts.length === 0 ? <p className="muted">No alerts.</p> : (
          <table><thead><tr><th>Title</th><th>Severity</th><th>Status</th><th>Rule</th><th>Hits</th><th>Created</th><th>Actions</th></tr></thead>
          <tbody>{alerts.map(a => (<tr key={a.id}><td>{a.title}</td><td><Pill value={a.severity} /></td><td><Pill value={a.status} /></td><td>{a.rule_name || '—'}</td><td>{a.hit_count}</td><td>{formatDate(a.created_at)}</td><td>
            {a.status === 'OPEN' && <button className="btn-secondary" onClick={() => action(a.id,'acknowledge')}>Ack</button>} {a.status !== 'RESOLVED' && <button className="btn-secondary" onClick={() => action(a.id,'resolve')}>Resolve</button>}
          </td></tr>))}</tbody></table>
        )}
      </Card>
      <Card title="Rules">
        {!rules ? <Status loading /> : rules.length === 0 ? <p className="muted">No rules.</p> : (
          <table><thead><tr><th>Name</th><th>Severity</th><th>Trigger</th><th>Threshold</th><th>Window</th><th>Enabled</th></tr></thead>
          <tbody>{rules.map(r => (<tr key={r.id}><td>{r.name}</td><td><Pill value={r.severity} /></td><td className="mono">{r.trigger}</td><td>{r.threshold}</td><td>{r.window_minutes}m</td><td>{r.enabled ? 'yes' : 'no'}</td></tr>))}</tbody></table>
        )}
      </Card>
    </div>
  )
}
