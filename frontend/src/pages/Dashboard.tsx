import { useEffect, useState } from 'react'
import { api, type ComplaintsKpis, type CasesKpis, type IocKpis, type OfficerKpi } from '../lib/api'

function KpiCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="card kpi">
      <span className="kpi-label">{label}</span>
      <span className="kpi-value">{value}</span>
      {sub && <span className="kpi-sub">{sub}</span>}
    </div>
  )
}

function Distribution({ title, data }: { title: string; data: Record<string, number> }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1])
  const max = Math.max(1, ...entries.map(([, v]) => v))
  return (
    <div className="card">
      <h3>{title}</h3>
      {entries.length === 0 ? (
        <p className="muted">No data</p>
      ) : (
        <ul className="bars">
          {entries.map(([key, value]) => (
            <li key={key}>
              <span className="bar-label">{key}</span>
              <div className="bar-track">
                <div className="bar-fill" style={{ width: `${(value / max) * 100}%` }} />
              </div>
              <span className="bar-value">{value}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function Dashboard() {
  const [complaints, setComplaints] = useState<ComplaintsKpis | null>(null)
  const [cases, setCases] = useState<CasesKpis | null>(null)
  const [iocs, setIocs] = useState<IocKpis | null>(null)
  const [officers, setOfficers] = useState<OfficerKpi[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([
      api.get<ComplaintsKpis>('/analytics/complaints'),
      api.get<CasesKpis>('/analytics/cases'),
      api.get<IocKpis>('/analytics/iocs'),
      api.get<{ officers: OfficerKpi[] }>('/analytics/officers'),
    ])
      .then(([c, k, i, o]) => {
        setComplaints(c)
        setCases(k)
        setIocs(i)
        setOfficers(o.officers)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load metrics'))
  }, [])

  if (error) {
    return <p className="error">{error}</p>
  }
  if (!complaints || !cases || !iocs) {
    return <p className="muted">Loading metrics…</p>
  }

  return (
    <div className="dashboard">
      <div className="kpi-row">
        <KpiCard label="Total Complaints" value={complaints.total} sub="all time" />
        <KpiCard label="New Complaints (30d)" value={complaints.daily_trend[Object.keys(complaints.daily_trend)[0]] ?? 0} sub="today" />
        <KpiCard label="Open Cases" value={cases.open} sub={`${cases.total} total`} />
        <KpiCard label="Closed Cases" value={cases.closed} />
        <KpiCard
          label="MTTR"
          value={cases.mttr_days === null ? '—' : `${cases.mttr_days}d`}
          sub={`SLA target ${cases.sla_target_days}d`}
        />
        <KpiCard label="IOCs Tracked" value={iocs.total} sub={`${iocs.new_in_window} new in 30d`} />
      </div>

      <div className="grid">
        <Distribution title="Complaints by Category" data={complaints.by_category} />
        <Distribution title="Complaints by Status" data={complaints.status_funnel} />
        <Distribution title="IOCs by Type" data={iocs.by_type} />
        <Distribution title="IOCs by Severity" data={iocs.by_severity} />
      </div>

      <div className="card">
        <h3>Officer Performance</h3>
        <table>
          <thead>
            <tr>
              <th>Officer</th>
              <th>Assigned</th>
              <th>Open</th>
              <th>Resolved</th>
              <th>SLA Hit Rate</th>
            </tr>
          </thead>
          <tbody>
            {officers?.map((o) => (
              <tr key={o.officer_id}>
                <td>
                  {o.full_name}
                  <span className="muted"> · {o.email}</span>
                </td>
                <td>{o.total_assigned}</td>
                <td>{o.open}</td>
                <td>{o.resolved}</td>
                <td>{o.sla_hit_rate === null ? '—' : `${Math.round(o.sla_hit_rate * 100)}%`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}