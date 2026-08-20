import { Navigate, NavLink, Outlet, Route, Routes } from 'react-router-dom'
import { useAuth, AuthProvider } from './lib/auth'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Cases from './pages/Cases'
import './App.css'

function ProtectedLayout() {
  const { user, loading } = useAuth()

  if (loading) {
    return <p className="muted">Loading…</p>
  }
  if (!user) {
    return <Navigate to="/login" replace />
  }

  return (
    <div className="shell">
      <nav className="sidebar">
        <h1 className="brand">CyberIntelX</h1>
        <NavLink to="/dashboard" className={({ isActive }) => (isActive ? 'active' : '')}>
          Dashboard
        </NavLink>
        <NavLink to="/cases" className={({ isActive }) => (isActive ? 'active' : '')}>
          Cases
        </NavLink>
        <span className="spacer" />
        <span className="muted">
          {user.full_name} ({user.role})
        </span>
      </nav>
      <main className="content">
        <Outlet />
      </main>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route element={<ProtectedLayout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/cases" element={<Cases />} />
        </Route>
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </AuthProvider>
  )
}