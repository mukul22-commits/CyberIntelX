import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { ApiError } from '../lib/api'

export default function Login() {
  const { login, completeMfa } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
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
        if (res.mfa_required && res.mfa_token) setMfaToken(res.mfa_token)
        else if (res.user) goHome(res.user.role)
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Login failed. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="login-page">
      <div className="login-ambient login-ambient-left" aria-hidden="true" />
      <div className="login-ambient login-ambient-right" aria-hidden="true" />
      <header className="login-header">
        <div className="login-brand-mark" aria-hidden="true">
          <svg viewBox="0 0 48 48" fill="none">
            <path d="M24 3.5 41 10v12.2c0 10.5-6.8 18.1-17 22.3C13.8 40.3 7 32.7 7 22.2V10L24 3.5Z" stroke="currentColor" strokeWidth="2.5" />
            <path d="M18.5 22v-3.2a5.5 5.5 0 0 1 11 0V22m-13 0h15v11h-15V22Z" stroke="currentColor" strokeWidth="2.5" strokeLinejoin="round" />
            <circle cx="24" cy="27" r="1.7" fill="currentColor" />
          </svg>
        </div>
        <div>
          <div className="login-brand-name">CyberIntel<span>X</span></div>
          <div className="login-brand-tagline">INTELLIGENCE &amp; SECURITY CONSOLE</div>
        </div>
      </header>

      <section className="login-card-wrap">
        <div className="login-card-glow" aria-hidden="true" />
        <form className="login-card" onSubmit={handleSubmit}>
          <div className="login-card-emblem" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none">
              <path d="M12 2.5 20 5.6v5.8c0 5-3.2 8.7-8 10.7-4.8-2-8-5.7-8-10.7V5.6l8-3.1Z" stroke="currentColor" strokeWidth="1.7" />
              <path d="m8.5 11.8 2.3 2.3 4.8-5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </div>
          <p className="login-eyebrow">{mfaToken ? 'IDENTITY VERIFICATION' : 'SECURE ACCESS'}</p>
          <h1>{mfaToken ? 'Verify your identity' : <>Welcome <span>back.</span></>}</h1>
          <p className="login-description">
            {mfaToken ? 'Enter the 6-digit code from your authenticator app.' : 'Sign in to continue to your CyberIntelX workspace.'}
          </p>

          {!mfaToken ? (
            <>
              <label className="login-field">
                <span>Email address</span>
                <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" placeholder="name@organization.com" />
              </label>
              <label className="login-field">
                <span>Password</span>
                <div className="login-password-wrap">
                  <input type={showPassword ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" placeholder="Enter your password" />
                  <button className="password-toggle" type="button" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? 'Hide password' : 'Show password'}>
                    {showPassword ? 'Hide' : 'Show'}
                  </button>
                </div>
              </label>
            </>
          ) : (
            <label className="login-field">
              <span>Authentication code</span>
              <input className="mfa-input" value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} required pattern="\\d{6}" maxLength={6} autoComplete="one-time-code" inputMode="numeric" placeholder="000000" />
            </label>
          )}

          {error && <p className="login-error" role="alert">{error}</p>}
          <button className="login-submit" type="submit" disabled={busy}>
            <span>{busy ? 'Please wait…' : mfaToken ? 'Verify & continue' : 'Sign in securely'}</span>
            {!busy && <span className="login-submit-arrow" aria-hidden="true">→</span>}
          </button>
          <div className="login-security-note"><span className="login-status-dot" />Protected access · Encrypted session</div>
        </form>
      </section>

      <footer className="login-footer">
        <span>CyberIntelX</span><i /><span>Building a safer digital India</span>
      </footer>
    </main>
  )
}
