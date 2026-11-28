import { useState, type FormEvent } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { ApiError } from '../lib/api'

export default function Login() {
  const { login, completeMfa } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [mfaToken, setMfaToken] = useState<string | null>(null)
  const [mfaCode, setMfaCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  function goHome(role: string) {
    navigate(role === 'admin' || role === 'system_auditor' ? '/dashboard' : '/cases')
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      if (mfaToken) {
        const user = await completeMfa(mfaToken, mfaCode)
        goHome(user.role)
      } else {
        const res = await login(email, password)
        if (res.mfa_required && res.mfa_token) {
          setMfaToken(res.mfa_token)
        } else if (res.user) {
          goHome(res.user.role)
        }
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Login failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-wrap">
      <form className="card login-card" onSubmit={handleSubmit}>
        <h1>CyberIntelX</h1>
        <p className="muted">Sign in to the intelligence console</p>
        {!mfaToken ? (
          <>
            <label>
              Email
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
            </label>
            <label>
              Password
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
            </label>
          </>
        ) : (
          <label>
            MFA Code
            <input value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} required pattern="\d{6}" maxLength={6} autoComplete="one-time-code" placeholder="6-digit code" />
          </label>
        )}
        {error && <p className="error">{error}</p>}
        <button type="submit" disabled={busy}>
          {busy ? 'Signing in…' : mfaToken ? 'Verify MFA' : 'Sign in'}
        </button>
        <p className="muted small" style={{ marginTop: 12 }}>
          <Link to="/public/complaint">Submit a public complaint</Link> · <Link to="/public/track">Track complaint</Link>
        </p>
      </form>
    </div>
  )
}
