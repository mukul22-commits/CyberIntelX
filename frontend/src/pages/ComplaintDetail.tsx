import { useEffect, useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../lib/api'
import type { Complaint, ComplaintTimelineEvent } from '../lib/types'
import { Card, Field, PageHeader, Pill, Status, formatDate } from '../components/ui'

const STATUSES = ['submitted','under_review','investigation_opened','evidence_requested','resolved','closed_no_action','rejected']

export default function ComplaintDetail() {
  const { id } = useParams<{ id: string }>()
  const [data, setData] = useState<Complaint | null>(null)
  const [timeline, setTimeline] = useState<ComplaintTimelineEvent[]>([])
  const [error, setError] = useState<string | null>(null)
  const [newStatus, setNewStatus] = useState('')
  const [notes, setNotes] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  function load() {
    if (!id) return
    Promise.all([
      api.get<Complaint>(`/complaints/${id}`),
      api.get<ComplaintTimelineEvent[]>(`/complaints/${id}/timeline`),
    ]).then(([c, t]) => { setData(c); setTimeline(t); setNotes(c.internal_notes || '') }).catch((e) => setError(e.message))
  }
  useEffect(load, [id]) // eslint-disable-line react-hooks/exhaustive-deps

  async function updateStatus() {
    if (!id || !newStatus) return
    setBusy(true); setError(null)
    try { await api.put(`/complaints/${id}/status`, { status: newStatus }); setNewStatus(''); load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setBusy(false) }
  }
  async function saveNotes(e: FormEvent) {
    e.preventDefault(); if (!id) return
    setBusy(true); setError(null)
    try { await api.put(`/complaints/${id}/notes`, { internal_notes: notes }); load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setBusy(false) }
  }
  async function addUpdate(e: FormEvent) {
    e.preventDefault(); if (!id) return
    setBusy(true); setError(null)
    try { await api.post(`/complaints/${id}/updates`, { message: msg, visible_to_public: false }); setMsg(''); load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setBusy(false) }
  }

  if (!data && !error) return <Status loading />
  if (error && !data) return <Status error={error} />
  if (!data) return null
  return (
    <div>
      <PageHeader title={`Complaint ${data.reference_number}`} />
      {error && <p className="error">{error}</p>}
      <div className="grid">
        <Card title="Details">
          <dl className="detail-list">
            <dt>Status</dt><dd><Pill value={data.status} /></dd>
            <dt>Category</dt><dd>{data.category}</dd>
            <dt>Subcategory</dt><dd>{data.subcategory || '—'}</dd>
            <dt>Contact</dt><dd>{data.contact_name || '—'} {data.contact_email ? `· ${data.contact_email}`:''} {data.contact_phone ? `· ${data.contact_phone}`:''}</dd>
            <dt>Officer</dt><dd>{data.officer_assigned || '—'}</dd>
            <dt>Created</dt><dd>{formatDate(data.created_at)}</dd>
          </dl>
          <p><strong>Description</strong></p>
          <p style={{whiteSpace:'pre-wrap'}}>{data.description}</p>
        </Card>
        <Card title="Actions">
          <Field label="Update status">
            <select value={newStatus} onChange={(e) => setNewStatus(e.target.value)}><option value="">Select…</option>{STATUSES.map(s => <option key={s} value={s}>{s}</option>)}</select>
          </Field>
          <button onClick={updateStatus} disabled={busy || !newStatus}>Apply Status</button>
          <hr/>
          <form onSubmit={saveNotes}>
            <Field label="Internal notes"><textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={4} /></Field>
            <button type="submit" disabled={busy}>Save Notes</button>
          </form>
          <hr/>
          <form onSubmit={addUpdate}>
            <Field label="Add update (internal)"><textarea value={msg} onChange={(e) => setMsg(e.target.value)} rows={2} required /></Field>
            <button type="submit" disabled={busy}>Post Update</button>
          </form>
        </Card>
      </div>
      <Card title="Timeline">
        {timeline.length === 0 ? <p className="muted">No timeline events.</p> : (
          <ul className="timeline">{timeline.map((e,i)=>(<li key={i}><strong>{e.kind}</strong> · {e.actor} · {formatDate(e.created_at)}{e.detail && <div className="muted">{e.detail}</div>}</li>))}</ul>
        )}
      </Card>
    </div>
  )
}
