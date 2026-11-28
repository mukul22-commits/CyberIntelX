import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import type { CaseSummary } from '../lib/types'
import { Card, Field, PageHeader, Pill, Status, formatDate } from '../components/ui'

export default function Cases() {
  const [cases, setCases] = useState<CaseSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [category, setCategory] = useState('other')
  const [priority, setPriority] = useState('MEDIUM')
  const [busy, setBusy] = useState(false)

  function load() {
    setError(null)
    api.get<CaseSummary[]>('/cases/')
      .then(setCases)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load cases'))
  }
  useEffect(load, [])

  async function create(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.post('/cases/', { title, description, category, priority, auto_assign: true })
      setShowForm(false)
      setTitle(''); setDescription('')
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create case')
    } finally { setBusy(false) }
  }

  if (!cases && !error) return <Status loading />
  return (
    <div>
      <PageHeader title="Cases" actions={<button onClick={() => setShowForm((v) => !v)}>{showForm ? 'Cancel' : 'New Case'}</button>} />
      {showForm && (
        <Card title="Create Case">
          <form onSubmit={create} className="form-grid">
            <Field label="Title"><input value={title} onChange={(e) => setTitle(e.target.value)} required minLength={5} maxLength={300} /></Field>
            <Field label="Category">
              <select value={category} onChange={(e) => setCategory(e.target.value)}>
                {['financial_fraud','identity_theft','cyberstalking','hacking','phishing','online_harassment','data_breach','ransomware','social_engineering','other'].map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </Field>
            <Field label="Priority">
              <select value={priority} onChange={(e) => setPriority(e.target.value)}>
                {['LOW','MEDIUM','HIGH','CRITICAL'].map(p => <option key={p} value={p}>{p}</option>)}
              </select>
            </Field>
            <Field label="Description"><textarea value={description} onChange={(e) => setDescription(e.target.value)} required minLength={20} rows={4} /></Field>
            <div><button type="submit" disabled={busy}>{busy ? 'Creating…' : 'Create'}</button></div>
          </form>
        </Card>
      )}
      {error && <p className="error">{error}</p>}
      <Card>
        {!cases || cases.length === 0 ? <p className="muted">No cases found.</p> : (
          <table>
            <thead><tr><th>Case #</th><th>Title</th><th>Category</th><th>Priority</th><th>Status</th><th>Created</th></tr></thead>
            <tbody>
              {cases.map((c) => (
                <tr key={c.id}>
                  <td><Link to={`/cases/${c.id}`}>{c.case_number}</Link></td>
                  <td>{c.title}</td>
                  <td>{c.category}</td>
                  <td><Pill value={c.priority} /></td>
                  <td><Pill value={c.status} /></td>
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
