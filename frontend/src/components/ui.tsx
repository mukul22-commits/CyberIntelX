import type { FormEvent, ReactNode } from 'react'

export function PageHeader({ title, actions }: { title: string; actions?: ReactNode }) {
  return (
    <div className="page-header">
      <h2>{title}</h2>
      {actions && <div className="page-actions">{actions}</div>}
    </div>
  )
}

export function Card({ title, children, className }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <div className={`card ${className || ''}`.trim()}>
      {title && <h3>{title}</h3>}
      {children}
    </div>
  )
}

export function Status({ loading, error, empty, emptyText }: { loading?: boolean; error?: string | null; empty?: boolean; emptyText?: string }) {
  if (loading) return <p className="muted">Loading…</p>
  if (error) return <p className="error">{error}</p>
  if (empty) return <p className="muted">{emptyText || 'No data available.'}</p>
  return null
}

export function Pill({ value }: { value: string }) {
  const cls = `pill pill-${String(value).toLowerCase().replace(/[^a-z0-9]+/g, '-')}`
  return <span className={cls}>{value}</span>
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  )
}

export function Button({
  children,
  onClick,
  type = 'button',
  disabled,
  variant,
}: {
  children: ReactNode
  onClick?: () => void
  type?: 'button' | 'submit'
  disabled?: boolean
  variant?: 'danger' | 'secondary'
}) {
  return (
    <button type={type} onClick={onClick} disabled={disabled} className={variant ? `btn-${variant}` : ''}>
      {children}
    </button>
  )
}

export function FormRow({ onSubmit, children }: { onSubmit: (e: FormEvent) => void; children: ReactNode }) {
  return (
    <form onSubmit={onSubmit} className="form-row">
      {children}
    </form>
  )
}

export function formatDate(value?: string | null): string {
  if (!value) return '—'
  const d = new Date(value)
  return Number.isNaN(d.getTime()) ? value : d.toLocaleString()
}

export function shortId(id: string): string {
  return id.length > 8 ? `${id.slice(0, 8)}…` : id
}
