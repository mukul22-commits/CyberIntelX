import { useEffect, useState } from 'react'
import { api, type CaseSummary } from '../lib/api'

export default function Cases() {
  const [cases, setCases] = useState<CaseSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .get<CaseSummary[]>('/cases/')
      .then(setCases)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load cases'))
  }, [])

  if (error) {
    return <p className="error">{error}</p>
  }
  if (!cases) {
    return <p className="muted">Loading cases…</p>
  }

  return (
    <div className="card">
      <h2>Cases</h2>
      <table>
        <thead>
          <tr>
            <th>Case #</th>
            <th>Title</th>
            <th>Category</th>
            <th>Priority</th>
            <th>Status</th>
            <th>Created</th>
          </tr>
        </thead>
        <tbody>
          {cases.map((c) => (
            <tr key={c.id}>
              <td>{c.case_number}</td>
              <td>{c.title}</td>
              <td>{c.category}</td>
              <td>{c.priority}</td>
              <td>
                <span className={`pill pill-${c.status.toLowerCase()}`}>{c.status}</span>
              </td>
              <td>{new Date(c.created_at).toLocaleDateString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}