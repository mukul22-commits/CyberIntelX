import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import type { AuditLogEntry, AuditVerify } from '../lib/types'
import { Card, PageHeader, Status, formatDate, shortId } from '../components/ui'

export default function AuditLog() {
  const [logs, setLogs] = useState<AuditLogEntry[] | null>(null)
  const [verify, setVerify] = useState<AuditVerify | null>(null)
  const [error, setError] = useState<string | null>(null)

  function load() {
    setError(null)
    Promise.all([api.get<AuditLogEntry[]>('/audit/?limit=100'), api.get<AuditVerify>('/audit/verify')])
      .then(([l, v]) => { setLogs(l); setVerify(v) })
      .catch((e) => setError(e.message))
  }
  useEffect(load, [])

  if (!logs && !error) return <Status loading />
  return (
    <div>
      <PageHeader title="Audit Log" actions={<button onClick={load}>Refresh</button>} />
      {verify && (
        <Card title="Chain Integrity">
          <p>Entries: {verify.total_entries} · Integrity: <strong>{verify.integrity_ok ? 'OK' : 'BROKEN'}</strong>{verify.broken_at != null ? ` (broken at ${verify.broken_at})` : ''}</p>
        </Card>
      )}
      {error && <p className="error">{error}</p>}
      <Card>
        {!logs || logs.length === 0 ? <p className="muted">No audit entries.</p> : (
          <table><thead><tr><th>Time</th><th>Action</th><th>Resource</th><th>Actor</th><th>Result</th><th>Block</th></tr></thead>
          <tbody>{logs.map(l => (<tr key={l.id}><td>{formatDate(l.created_at)}</td><td className="mono">{l.action}</td><td>{l.resource_type}{l.resource_id ? `:${shortId(l.resource_id)}`:''}</td><td>{l.actor_role||'—'}</td><td>{l.result||'—'}</td><td>{l.block_index}</td></tr>))}</tbody></table>
        )}
      </Card>
    </div>
  )
}
