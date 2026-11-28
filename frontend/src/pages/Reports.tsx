import { useEffect, useState, type FormEvent } from 'react'
import { api, download } from '../lib/api'
import type { Report } from '../lib/types'
import { Card, Field, PageHeader, Pill, Status, formatDate } from '../components/ui'

const TYPES = ['complaints_csv','cases_csv','iocs_csv']

export default function Reports() {
  const [reports, setReports] = useState<Report[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [reportType, setReportType] = useState(TYPES[0])
  const [days, setDays] = useState(30)
  const [busy, setBusy] = useState(false)

  function load() { api.get<Report[]>('/reports/').then(setReports).catch((e) => setError(e.message)) }
  useEffect(load, [])

  async function generate(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(null)
    try { await api.post('/reports/', { report_type: reportType, days }); load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setBusy(false) }
  }
  async function dl(r: Report) {
    try { await download(`/reports/${r.id}/download`, `${r.report_type}-${r.id}.csv`) }
    catch (e) { setError(e instanceof Error ? e.message : 'Download failed') }
  }

  if (!reports && !error) return <Status loading />
  return (
    <div>
      <PageHeader title="Reports" />
      <Card title="Generate Report (CSV)">
        <form onSubmit={generate} className="form-grid form-inline">
          <Field label="Type"><select value={reportType} onChange={(e)=>setReportType(e.target.value)}>{TYPES.map(t=><option key={t} value={t}>{t}</option>)}</select></Field>
          <Field label="Days"><input type="number" min={1} max={365} value={days} onChange={(e)=>setDays(Number(e.target.value))} /></Field>
          <div style={{alignSelf:'end'}}><button type="submit" disabled={busy}>{busy?'Generating…':'Generate'}</button></div>
        </form>
        <p className="muted small">Backend currently supports CSV exports only. PDF report generation is not yet implemented in the API.</p>
      </Card>
      {error && <p className="error">{error}</p>}
      <Card>
        {!reports || reports.length === 0 ? <p className="muted">No reports.</p> : (
          <table><thead><tr><th>Type</th><th>Status</th><th>Rows</th><th>Created</th><th>Actions</th></tr></thead>
          <tbody>{reports.map(r => (<tr key={r.id}><td>{r.report_type}</td><td><Pill value={r.status} /></td><td>{r.row_count ?? '—'}</td><td>{formatDate(r.created_at)}</td><td>{r.status==='DONE' && <button className="btn-secondary" onClick={()=>dl(r)}>Download</button>}</td></tr>))}</tbody></table>
        )}
      </Card>
    </div>
  )
}
