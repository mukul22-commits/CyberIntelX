import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../lib/api'
import type { AdminUser } from '../lib/types'
import { Card, Field, PageHeader, Pill, Status, formatDate } from '../components/ui'

const ROLES = ['officer','investigator','analyst','supervisor','admin','system_auditor']

export default function AdminUsers() {
  const [users, setUsers] = useState<AdminUser[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState('officer')
  const [busy, setBusy] = useState(false)

  function load() { api.get<AdminUser[]>('/admin/users').then(setUsers).catch((e) => setError(e.message)) }
  useEffect(load, [])

  async function create(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(null)
    try { await api.post('/admin/users', { email, full_name: fullName, password, role }); setEmail(''); setFullName(''); setPassword(''); load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setBusy(false) }
  }
  async function toggle(u: AdminUser) {
    try { await api.put(`/admin/users/${u.id}`, { is_active: !u.is_active }); load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Failed') }
  }

  if (!users && !error) return <Status loading />
  return (
    <div>
      <PageHeader title="User Management" />
      <Card title="Create User">
        <form onSubmit={create} className="form-grid form-inline">
          <Field label="Email"><input type="email" value={email} onChange={(e)=>setEmail(e.target.value)} required /></Field>
          <Field label="Full name"><input value={fullName} onChange={(e)=>setFullName(e.target.value)} required minLength={2} /></Field>
          <Field label="Password"><input type="password" value={password} onChange={(e)=>setPassword(e.target.value)} required minLength={12} /></Field>
          <Field label="Role"><select value={role} onChange={(e)=>setRole(e.target.value)}>{ROLES.map(r=><option key={r} value={r}>{r}</option>)}</select></Field>
          <div style={{alignSelf:'end'}}><button type="submit" disabled={busy}>{busy?'Creating…':'Create'}</button></div>
        </form>
      </Card>
      {error && <p className="error">{error}</p>}
      <Card>
        {!users || users.length === 0 ? <p className="muted">No users.</p> : (
          <table><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Active</th><th>Created</th><th>Actions</th></tr></thead>
          <tbody>{users.map(u => (<tr key={u.id}><td>{u.full_name}</td><td>{u.email}</td><td><Pill value={u.role} /></td><td>{u.is_active?'yes':'no'}</td><td>{formatDate(u.created_at)}</td><td><button className="btn-secondary" onClick={()=>toggle(u)}>{u.is_active?'Disable':'Enable'}</button></td></tr>))}</tbody></table>
        )}
      </Card>
    </div>
  )
}
