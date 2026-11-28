import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import type { PublicComplaintDetail, PublicComplaintUpdate } from '../lib/types'
import { Card, Field, PageHeader, Pill, formatDate } from '../components/ui'

export default function TrackComplaint() {
  const [ref, setRef] = useState('')
  const [data, setData] = useState<PublicComplaintDetail | null>(null)
  const [updates, setUpdates] = useState<PublicComplaintUpdate[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function track(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(null); setData(null); setUpdates(null)
    try {
      const [d, u] = await Promise.all([
        api.get<PublicComplaintDetail>(`/public/complaints/${encodeURIComponent(ref.trim())}`),
        api.get<PublicComplaintUpdate[]>(`/public/complaints/${encodeURIComponent(ref.trim())}/updates`),
      ])
      setData(d); setUpdates(u)
    } catch (e) { setError(e instanceof ApiError ? e.message : 'Not found') } finally { setBusy(false) }
  }

  return (
    <div style={{maxWidth:720, margin:'24px auto'}}>
      <PageHeader title="Track Complaint" />
      <Card>
        <form onSubmit={track} className="form-grid form-inline">
          <Field label="Reference number"><input value={ref} onChange={(e)=>setRef(e.target.value)} required placeholder="CIX-..." /></Field>
          <div style={{alignSelf:'end'}}><button type="submit" disabled={busy}>{busy?'Checking…':'Track'}</button></div>
        </form>
        {error && <p className="error">{error}</p>}
        <p className="muted small"><Link to="/login">Officer login</Link> · <Link to="/public/complaint">Submit complaint</Link></p>
      </Card>
      {data && (
        <Card title={`Status: ${data.reference_number}`}>
          <dl className="detail-list">
            <dt>Status</dt><dd><Pill value={data.status} /> {data.status_label}</dd>
            <dt>Category</dt><dd>{data.category}</dd>
            <dt>Created</dt><dd>{formatDate(data.created_at)}</dd>
            <dt>Updated</dt><dd>{formatDate(data.updated_at)}</dd>
          </dl>
          <p><strong>Description</strong></p><p style={{whiteSpace:'pre-wrap'}}>{data.description}</p>
        </Card>
      )}
      {updates && (
        <Card title="Public Updates">
          {updates.length === 0 ? <p className="muted">No public updates yet.</p> : (
            <ul className="timeline">{updates.map(u => (<li key={u.id}><strong>{formatDate(u.created_at)}</strong> {u.created_by ? `· ${u.created_by}`:''}<div>{u.message}</div></li>))}</ul>
          )}
        </Card>
      )}
    </div>
  )
}
