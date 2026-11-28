import { useEffect, useState } from 'react'
import { api, type ComplaintsKpis, type CasesKpis, type IocKpis, type OfficerKpi } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Card, PageHeader, Status } from '../components/ui'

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
    <Card title={title}>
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
    </Card>
  )
}

export default function Dashboard() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [complaints, setComplaints] = useState<ComplaintsKpis | null>(null)
  const [cases, setCases] = useState<CasesKpis | null>(null)
  const [iocs, setIocs] = useState<IocKpis | null>(null)
  const [officers, setOfficers] = useState<OfficerKpi[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!isAdmin) {
      setLoading(false)
      return
    }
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
      .finally(() => setLoading(false))
  }, [isAdmin])

  if (!isAdmin) {
    return (
      <div>
        <PageHeader title="Dashboard" />
        <Card>
          <p>Welcome, <strong>{user?.full_name}</strong> ({user?.role}).</p>
          <p className="muted">Analytics KPIs are available to admin users. Use the sidebar to access Cases, Complaints, Threat Intel, IOCs, and Alerts.</p>
        </Card>
      </div>
    )
  }

  if (loading) return <Status loading />
  if (error) return <Status error={error} />
  if (!complaints || !cases || !iocs) return <Status empty emptyText="No analytics data available." />

  const today = new Date().toISOString().slice(0, 10)
  const newToday = complaints.daily_trend[today] ?? 0

  return (
    <div className="dashboard">
      <PageHeader title="Dashboard" />
      <div className="kpi-row">
        <KpiCard label="Total Complaints" value={complaints.total} sub="all time" />
        <KpiCard label="New Complaints (today)" value={newToday} sub={`${complaints.window_days}d window`} />
        <KpiCard label="Open Cases" value={cases.open} sub={`${cases.total} total`} />
        <KpiCard label="Closed Cases" value={cases.closed} />
        <KpiCard label="MTTR" value={cases.mttr_days === null ? '—' : `${cases.mttr_days}d`} sub={`SLA target ${cases.sla_target_days}d`} />
        <KpiCard label="IOCs Tracked" value={iocs.total} sub={`${iocs.new_in_window} new in ${complaints.window_days}d`} />
      </div>

      <div className="grid">
        <Distribution title="Complaints by Category" data={complaints.by_category} />
        <Distribution title="Complaints by Status" data={complaints.status_funnel} />
        <Distribution title="IOCs by Type" data={iocs.by_type} />
        <Distribution title="IOCs by Severity" data={iocs.by_severity} />
      </div>

      <Card title="Officer Performance">
        {!officers || officers.length === 0 ? (
          <p className="muted">No officer data.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Officer</th><th>Assigned</th><th>Open</th><th>Resolved</th><th>SLA Hit Rate</th>
              </tr>
            </thead>
            <tbody>
              {officers.map((o) => (
                <tr key={o.officer_id}>
                  <td>{o.full_name}<span className="muted"> · {o.email}</span></td>
                  <td>{o.total_assigned}</td>
                  <td>{o.open}</td>
                  <td>{o.resolved}</td>
                  <td>{o.sla_hit_rate === null ? '—' : `${Math.round(o.sla_hit_rate * 100)}%`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  )
}
