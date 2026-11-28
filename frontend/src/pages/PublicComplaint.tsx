import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import { Card, Field, PageHeader } from '../components/ui'

const CATEGORIES = ['financial_fraud','identity_theft','cyberstalking','hacking','phishing','online_harassment','data_breach','ransomware','social_engineering','other']

export default function PublicComplaint() {
  const [category, setCategory] = useState(CATEGORIES[0])
  const [description, setDescription] = useState('')
  const [incidentDatetime, setIncidentDatetime] = useState('')
  const [contactName, setContactName] = useState('')
  const [contactEmail, setContactEmail] = useState('')
  const [contactPhone, setContactPhone] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<{ reference_number: string } | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(null); setResult(null)
    try {
      const res = await api.post<{ reference_number: string }>('/public/complaints', {
        category, description, incident_datetime: new Date(incidentDatetime).toISOString(),
        contact_name: contactName, contact_email: contactEmail || undefined, contact_phone: contactPhone || undefined,
      })
      setResult(res)
    } catch (e) { setError(e instanceof ApiError ? e.message : 'Submission failed') } finally { setBusy(false) }
  }

  return (
    <div style={{maxWidth:720, margin:'24px auto'}}>
      <PageHeader title="Submit a Complaint (Public)" />
      <Card>
        {result ? (
          <div>
            <p>Complaint submitted successfully.</p>
            <p><strong>Reference number:</strong> <span className="mono">{result.reference_number}</span></p>
            <p className="muted">Save this reference to track your complaint. <Link to="/public/track">Track status</Link></p>
          </div>
        ) : (
          <form onSubmit={submit} className="form-grid">
            <Field label="Category"><select value={category} onChange={(e)=>setCategory(e.target.value)}>{CATEGORIES.map(c=><option key={c} value={c}>{c}</option>)}</select></Field>
            <Field label="Incident date/time"><input type="datetime-local" value={incidentDatetime} onChange={(e)=>setIncidentDatetime(e.target.value)} required /></Field>
            <Field label="Contact name"><input value={contactName} onChange={(e)=>setContactName(e.target.value)} required minLength={2} /></Field>
            <Field label="Contact email"><input type="email" value={contactEmail} onChange={(e)=>setContactEmail(e.target.value)} /></Field>
            <Field label="Contact phone"><input value={contactPhone} onChange={(e)=>setContactPhone(e.target.value)} /></Field>
            <Field label="Description"><textarea value={description} onChange={(e)=>setDescription(e.target.value)} required minLength={20} maxLength={5000} rows={5} /></Field>
            {error && <p className="error">{error}</p>}
            <button type="submit" disabled={busy}>{busy?'Submitting…':'Submit Complaint'}</button>
          </form>
        )}
        <p className="muted small" style={{marginTop:12}}><Link to="/login">Officer login</Link></p>
      </Card>
    </div>
  )
}
