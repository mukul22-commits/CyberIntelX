import { useEffect, useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../lib/api'
import type { CaseDetail as CaseDetailT, CaseTimelineEvent } from '../lib/types'
import { Card, Field, PageHeader, Pill, Status, formatDate } from '../components/ui'

const STATUSES = ['OPEN','ASSIGNED','IN_PROGRESS','PENDING_EVIDENCE','RESOLVED','CLOSED','ESCALATED']

export default function CaseDetail() {
  const { id } = useParams<{ id: string }>()
  const [data, setData] = useState<CaseDetailT | null>(null)
  const [timeline, setTimeline] = useState<CaseTimelineEvent[]>([])
  const [error, setError] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const [newStatus, setNewStatus] = useState('')
  const [busy, setBusy] = useState(false)

  function load() {
    if (!id) return
    Promise.all([
      api.get<CaseDetailT>(`/cases/${id}`),
      api.get<CaseTimelineEvent[]>(`/cases/${id}/timeline`),
    ]).then(([c, t]) => { setData(c); setTimeline(t) }).catch((e) => setError(e.message))
  }
  useEffect(load, [id]) // eslint-disable-line react-hooks/exhaustive-deps

  async function addNote(e: FormEvent) {
    e.preventDefault(); if (!id) return
    setBusy(true)
    try { await api.post(`/cases/${id}/notes`, { content: note, is_internal: true }); setNote(''); load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setBusy(false) }
  }
  async function changeStatus() {
    if (!id || !newStatus) return
    setBusy(true)
    try { await api.post(`/cases/${id}/status`, { status: newStatus }); setNewStatus(''); load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Status change failed') } finally { setBusy(false) }
  }

  if (!data && !error) return <Status loading />
  if (error && !data) return <Status error={error} />
  if (!data) return null
  return (
    <div>
      <PageHeader title={`${data.case_number}: ${data.title}`} />
      {error && <p className="error">{error}</p>}
      <div className="grid">
        <Card title="Details">
          <dl className="detail-list">
            <dt>Status</dt><dd><Pill value={data.status} /></dd>
            <dt>Priority</dt><dd><Pill value={data.priority} /></dd>
            <dt>Category</dt><dd>{data.category}</dd>
            <dt>Assigned Officer</dt><dd>{data.assigned_officer_id || '—'}</dd>
            <dt>Created</dt><dd>{formatDate(data.created_at)}</dd>
            <dt>Updated</dt><dd>{formatDate(data.updated_at)}</dd>
          </dl>
          <p><strong>Description</strong></p>
          <p style={{whiteSpace:'pre-wrap'}}>{data.description}</p>
        </Card>
        <Card title="Actions">
          <Field label="Change status">
            <select value={newStatus} onChange={(e) => setNewStatus(e.target.value)}>
              <option value="">Select…</option>
              {STATUSES.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
          </Field>
          <button onClick={changeStatus} disabled={busy || !newStatus}>Update Status</button>
          <hr/>
          <form onSubmit={addNote}>
            <Field label="Add note"><textarea value={note} onChange={(e) => setNote(e.target.value)} rows={3} required /></Field>
            <button type="submit" disabled={busy}>Add Note</button>
          </form>
        </Card>
      </div>
      <Card title="Timeline">
        {timeline.length === 0 ? <p className="muted">No timeline events.</p> : (
          <ul className="timeline">
            {timeline.map((e, i) => (
              <li key={i}><strong>{e.kind}</strong> · {e.actor} · {formatDate(e.created_at)}
                {e.old_status && e.new_status && <span> ({e.old_status} → {e.new_status})</span>}
                {e.note && <div className="muted">{e.note}</div>}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
