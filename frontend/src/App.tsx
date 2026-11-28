import { Navigate, NavLink, Outlet, Route, Routes } from 'react-router-dom'
import { useAuth, AuthProvider } from './lib/auth'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Cases from './pages/Cases'
import CaseDetail from './pages/CaseDetail'
import Complaints from './pages/Complaints'
import ComplaintDetail from './pages/ComplaintDetail'
import ThreatIntel from './pages/ThreatIntel'
import Iocs from './pages/Iocs'
import Alerts from './pages/Alerts'
import AdminUsers from './pages/AdminUsers'
import AuditLog from './pages/AuditLog'
import Reports from './pages/Reports'
import PublicComplaint from './pages/PublicComplaint'
import TrackComplaint from './pages/TrackComplaint'
import './App.css'

const ALL_ROLES = ['officer', 'investigator', 'analyst', 'supervisor', 'admin', 'system_auditor']
const OFFICER_ROLES = ['officer', 'investigator', 'analyst', 'supervisor', 'admin']
const ADMIN_ROLES = ['admin']

function ProtectedLayout() {
  const { user, loading, logout } = useAuth()

  if (loading) {
    return <p className="muted" style={{ padding: 24 }}>Loading…</p>
  }
  if (!user) {
    return <Navigate to="/login" replace />
  }

  const can = (roles: string[]) => roles.includes(user.role)

  return (
    <div className="shell">
      <nav className="sidebar">
        <h1 className="brand">CyberIntelX</h1>
        {can(ALL_ROLES) && <NavLink to="/dashboard">Dashboard</NavLink>}
        {can(OFFICER_ROLES) && <NavLink to="/cases">Cases</NavLink>}
        {can(OFFICER_ROLES) && <NavLink to="/complaints">Complaints</NavLink>}
        {can(OFFICER_ROLES) && <NavLink to="/intel">Threat Intel</NavLink>}
        {can(OFFICER_ROLES) && <NavLink to="/iocs">IOCs</NavLink>}
        {can(OFFICER_ROLES) && <NavLink to="/alerts">Alerts</NavLink>}
        {can(ADMIN_ROLES) && <NavLink to="/users">Users</NavLink>}
        {can(ADMIN_ROLES) && <NavLink to="/audit">Audit Log</NavLink>}
        {can(ADMIN_ROLES) && <NavLink to="/reports">Reports</NavLink>}
        <span className="spacer" />
        <span className="muted small">{user.full_name} ({user.role})</span>
        <button className="btn-secondary" onClick={() => void logout()}>Logout</button>
      </nav>
      <main className="content">
        <Outlet />
      </main>
    </div>
  )
}

function RoleGuard({ roles, children }: { roles: string[]; children: React.ReactElement }) {
  const { user } = useAuth()
  if (!user || !roles.includes(user.role)) {
    return <div className="card"><p className="error">Access denied for role "{user?.role ?? 'unknown'}".</p></div>
  }
  return children
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/public/complaint" element={<PublicComplaint />} />
        <Route path="/public/track" element={<TrackComplaint />} />
        <Route element={<ProtectedLayout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/cases" element={<RoleGuard roles={OFFICER_ROLES}><Cases /></RoleGuard>} />
          <Route path="/cases/:id" element={<RoleGuard roles={OFFICER_ROLES}><CaseDetail /></RoleGuard>} />
          <Route path="/complaints" element={<RoleGuard roles={OFFICER_ROLES}><Complaints /></RoleGuard>} />
          <Route path="/complaints/:id" element={<RoleGuard roles={OFFICER_ROLES}><ComplaintDetail /></RoleGuard>} />
          <Route path="/intel" element={<RoleGuard roles={OFFICER_ROLES}><ThreatIntel /></RoleGuard>} />
          <Route path="/iocs" element={<RoleGuard roles={OFFICER_ROLES}><Iocs /></RoleGuard>} />
          <Route path="/alerts" element={<RoleGuard roles={OFFICER_ROLES}><Alerts /></RoleGuard>} />
          <Route path="/users" element={<RoleGuard roles={ADMIN_ROLES}><AdminUsers /></RoleGuard>} />
          <Route path="/audit" element={<RoleGuard roles={ADMIN_ROLES}><AuditLog /></RoleGuard>} />
          <Route path="/reports" element={<RoleGuard roles={ADMIN_ROLES}><Reports /></RoleGuard>} />
        </Route>
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </AuthProvider>
  )
}
