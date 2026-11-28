import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import type { Complaint, ComplaintSummary } from '../lib/types'
import { Card, Field, PageHeader, Pill, Status, formatDate } from '../components/ui'

export default function Complaints() {
  const [items, setItems] = useState<Complaint[] | null>(null)
  const [summary, setSummary] = useState<ComplaintSummary | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState('')
  const [q, setQ] = useState('')

  function load() {
    setError(null)
    const qs = new URLSearchParams()
    if (status) qs.set('status', status)
    if (q) qs.set('q', q)
    const suffix = qs.toString() ? `?${qs}` : ''
    Promise.all([
      api.get<Complaint[]>(`/complaints/${suffix}`),
      api.get<ComplaintSummary>('/complaints/summary'),
    ]).then(([list, sum]) => { setItems(list); setSummary(sum) })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load complaints'))
  }
  useEffect(load, []) // eslint-disable-line react-hooks/exhaustive-deps

  if (!items && !error) return <Status loading />
  return (
    <div>
      <PageHeader title="Complaints" actions={<button onClick={load}>Refresh</button>} />
      {summary && (
        <div className="kpi-row">
          <div className="card kpi"><span className="kpi-label">Total</span><span className="kpi-value">{summary.total}</span></div>
          <div className="card kpi"><span className="kpi-label">Pending</span><span className="kpi-value">{summary.pending}</span></div>
          <div className="card kpi"><span className="kpi-label">Resolved</span><span className="kpi-value">{summary.resolved}</span></div>
        </div>
      )}
      <Card>
        <div className="filters">
          <Field label="Status"><select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All</option>
            {['submitted','under_review','investigation_opened','evidence_requested','resolved','closed_no_action','rejected'].map(s => <option key={s} value={s}>{s}</option>)}
          </select></Field>
          <Field label="Search"><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="ref or description" /></Field>
          <button onClick={load}>Apply</button>
        </div>
      </Card>
      {error && <p className="error">{error}</p>}
      <Card>
        {!items || items.length === 0 ? <p className="muted">No complaints found.</p> : (
          <table>
            <thead><tr><th>Reference</th><th>Category</th><th>Status</th><th>Officer</th><th>Created</th></tr></thead>
            <tbody>
              {items.map((c) => (
                <tr key={c.id}>
                  <td><Link to={`/complaints/${c.id}`}>{c.reference_number}</Link></td>
                  <td>{c.category}</td>
                  <td><Pill value={c.status} /></td>
                  <td>{c.officer_assigned || '—'}</td>
                  <td>{formatDate(c.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  )
}
