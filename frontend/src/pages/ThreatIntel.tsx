import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import type { CollectorStatus, IntelEvent, ThreatFeedItem } from '../lib/types'
import { Card, PageHeader, Pill, Status, formatDate } from '../components/ui'

export default function ThreatIntel() {
  const [events, setEvents] = useState<IntelEvent[] | null>(null)
  const [feed, setFeed] = useState<ThreatFeedItem[] | null>(null)
  const [collectors, setCollectors] = useState<CollectorStatus[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<'events' | 'feed' | 'collectors'>('events')

  useEffect(() => {
    Promise.allSettled([
      api.get<IntelEvent[]>('/intel/events?limit=50'),
      api.get<ThreatFeedItem[]>('/threat-monitoring/feed?limit=50'),
      api.get<CollectorStatus[]>('/intel/collectors'),
    ]).then(([e, f, c]) => {
      if (e.status === 'fulfilled') setEvents(e.value); else setError(e.reason?.message || 'Failed to load events')
      if (f.status === 'fulfilled') setFeed(f.value)
      if (c.status === 'fulfilled') setCollectors(c.value) // admin-only; ok to be null
    })
  }, [])

  return (
    <div>
      <PageHeader title="Threat Intelligence" />
      <div className="tabs">
        {(['events','feed','collectors'] as const).map(t => (
          <button key={t} className={tab===t?'active':''} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      {error && tab==='events' && <p className="error">{error}</p>}
      {tab === 'events' && (
        <Card title="Intel Events">
          {!events ? <Status loading /> : events.length === 0 ? <p className="muted">No events.</p> : (
            <table><thead><tr><th>Title</th><th>Source</th><th>Severity</th><th>Score</th><th>Created</th></tr></thead>
            <tbody>{events.map(e => (<tr key={e.id}><td>{e.link ? <a href={e.link} target="_blank" rel="noreferrer">{e.title}</a> : e.title}</td><td>{e.source}</td><td><Pill value={e.severity} /></td><td>{e.threat_score ?? '—'}</td><td>{formatDate(e.created_at)}</td></tr>))}</tbody></table>
          )}
        </Card>
      )}
      {tab === 'feed' && (
        <Card title="Threat Feed">
          {!feed ? <Status loading /> : feed.length === 0 ? <p className="muted">No feed items.</p> : (
            <table><thead><tr><th>Title</th><th>Source</th><th>Created</th></tr></thead>
            <tbody>{feed.map(f => (<tr key={f.id}><td>{f.link ? <a href={f.link} target="_blank" rel="noreferrer">{f.title}</a> : f.title}</td><td>{f.source}</td><td>{formatDate(f.created_at)}</td></tr>))}</tbody></table>
          )}
        </Card>
      )}
      {tab === 'collectors' && (
        <Card title="Collectors (admin)">
          {!collectors ? <p className="muted">Collector status unavailable (admin-only or not loaded).</p> : collectors.length === 0 ? <p className="muted">No collectors.</p> : (
            <table><thead><tr><th>Name</th><th>Label</th><th>Last Status</th><th>Last Run</th><th>Items Added</th></tr></thead>
            <tbody>{collectors.map(c => (<tr key={c.name}><td>{c.name}</td><td>{c.label}</td><td>{c.last_status ?? '—'}</td><td>{formatDate(c.last_run_at)}</td><td>{c.items_added}</td></tr>))}</tbody></table>
          )}
        </Card>
      )}
    </div>
  )
}
