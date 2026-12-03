import { AlertTriangle, Inbox, Loader2, X } from 'lucide-react'
import { forwardRef, useEffect } from 'react'
import { statusMeta } from '../lib/format'

export const cx = (...c) => c.filter(Boolean).join(' ')

const BTN = {
  primary: 'bg-accent text-white hover:bg-accent-hover border border-transparent',
  secondary: 'bg-surface-2 text-fg border border-line hover:bg-surface-3 hover:border-line-strong',
  ghost: 'text-muted hover:text-fg hover:bg-surface-3 border border-transparent',
  danger: 'bg-danger-soft text-danger border border-transparent hover:border-danger/40',
  success: 'bg-success text-white hover:brightness-110 border border-transparent',
}
const SIZE = { xs: 'h-7 px-2 text-xs gap-1', sm: 'h-8 px-3 text-[13px] gap-1.5', md: 'h-9 px-4 text-sm gap-2', lg: 'h-11 px-5 text-[15px] gap-2' }

export const Button = forwardRef(function Button(
  { variant = 'secondary', size = 'md', loading = false, icon: Icon, className, children, disabled, ...props }, ref,
) {
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={cx('inline-flex items-center justify-center rounded-md font-medium whitespace-nowrap transition-colors',
        'disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer', BTN[variant], SIZE[size], className)}
      {...props}
    >
      {loading ? <Loader2 className="size-4 animate-spin" /> : Icon ? <Icon className="size-4 shrink-0" /> : null}
      {children}
    </button>
  )
})

export function Card({ className, children, ...props }) {
  return <div className={cx('rounded-lg border border-line bg-surface', className)} {...props}>{children}</div>
}

export function CardHeader({ title, subtitle, action, icon: Icon }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-3.5">
      <div className="min-w-0">
        <h3 className="flex items-center gap-2 text-sm font-semibold">{Icon && <Icon className="size-4 text-muted" />}{title}</h3>
        {subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

const TONES = {
  neutral: 'bg-surface-3 text-muted',
  accent: 'bg-accent-soft text-accent',
  success: 'bg-success-soft text-success',
  warning: 'bg-warning-soft text-warning',
  danger: 'bg-danger-soft text-danger',
}

export function Badge({ tone = 'neutral', className, children }) {
  return <span className={cx('inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-medium whitespace-nowrap', TONES[tone], className)}>{children}</span>
}

export function DifficultyBadge({ difficulty }) {
  const tone = { easy: 'success', medium: 'warning', hard: 'danger' }[difficulty] || 'neutral'
  return <Badge tone={tone} className="capitalize">{difficulty}</Badge>
}

export function StatusBadge({ status }) {
  const m = statusMeta(status)
  return <Badge tone={m.tone}>{m.label}</Badge>
}

export const Input = forwardRef(function Input({ label, error, hint, className, id, ...props }, ref) {
  const inputId = id || props.name
  return (
    <label className="block" htmlFor={inputId}>
      {label && <span className="mb-1.5 block text-[13px] font-medium text-fg">{label}</span>}
      <input
        ref={ref}
        id={inputId}
        className={cx('h-10 w-full rounded-md border bg-surface-2 px-3 text-sm text-fg placeholder:text-subtle',
          'focus:outline-none focus:border-accent transition-colors', error ? 'border-danger' : 'border-line', className)}
        aria-invalid={Boolean(error)}
        {...props}
      />
      {error ? <span className="mt-1 block text-xs text-danger">{error}</span>
        : hint ? <span className="mt-1 block text-xs text-subtle">{hint}</span> : null}
    </label>
  )
})

export function Select({ label, className, children, ...props }) {
  return (
    <label className="block">
      {label && <span className="mb-1.5 block text-[13px] font-medium">{label}</span>}
      <select
        className={cx('h-9 w-full rounded-md border border-line bg-surface-2 px-2.5 text-sm text-fg focus:outline-none focus:border-accent cursor-pointer', className)}
        {...props}
      >{children}</select>
    </label>
  )
}

export function Spinner({ className }) {
  return <Loader2 className={cx('size-5 animate-spin text-muted', className)} />
}

export function PageLoader({ label = 'Loading…' }) {
  return <div className="flex h-64 items-center justify-center gap-2 text-sm text-muted"><Spinner />{label}</div>
}

export function EmptyState({ icon: Icon = Inbox, title, description, action, className }) {
  return (
    <div className={cx('flex flex-col items-center justify-center px-6 py-10 text-center', className)}>
      <div className="mb-3 rounded-full bg-surface-3 p-3"><Icon className="size-5 text-muted" /></div>
      <p className="text-sm font-medium">{title}</p>
      {description && <p className="mt-1 max-w-sm text-[13px] text-muted">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry, className }) {
  return (
    <div className={cx('flex flex-col items-center justify-center px-6 py-10 text-center', className)}>
      <div className="mb-3 rounded-full bg-danger-soft p-3"><AlertTriangle className="size-5 text-danger" /></div>
      <p className="text-sm font-medium">Couldn't load this</p>
      <p className="mt-1 max-w-md text-[13px] text-muted">{error?.message || String(error)}</p>
      {onRetry && <Button size="sm" className="mt-4" onClick={onRetry}>Try again</Button>}
    </div>
  )
}

export function Notice({ tone = 'warning', icon: Icon = AlertTriangle, title, children, className }) {
  return (
    <div className={cx('flex gap-3 rounded-md border px-3.5 py-3 text-[13px]', {
      warning: 'border-warning/30 bg-warning-soft', danger: 'border-danger/30 bg-danger-soft',
      accent: 'border-accent/30 bg-accent-soft', success: 'border-success/30 bg-success-soft',
    }[tone], className)}>
      <Icon className={cx('mt-0.5 size-4 shrink-0', { warning: 'text-warning', danger: 'text-danger', accent: 'text-accent', success: 'text-success' }[tone])} />
      <div className="min-w-0">{title && <p className="font-medium">{title}</p>}<div className="text-muted">{children}</div></div>
    </div>
  )
}

export function Tabs({ tabs, value, onChange, className, size = 'md' }) {
  return (
    <div role="tablist" className={cx('flex items-center gap-0.5 overflow-x-auto', className)}>
      {tabs.map((t) => (
        <button
          key={t.id}
          role="tab"
          aria-selected={value === t.id}
          onClick={() => onChange(t.id)}
          className={cx('relative inline-flex items-center gap-1.5 whitespace-nowrap font-medium transition-colors cursor-pointer',
            size === 'sm' ? 'h-8 px-2.5 text-xs' : 'h-9 px-3 text-[13px]',
            value === t.id ? 'text-fg after:absolute after:inset-x-2 after:-bottom-px after:h-0.5 after:bg-accent' : 'text-muted hover:text-fg')}
        >
          {t.icon && <t.icon className="size-3.5" />}{t.label}
          {t.count !== undefined && t.count !== null && (
            <span className={cx('rounded px-1 text-[10px]', t.countTone === 'danger' ? 'bg-danger-soft text-danger' : 'bg-surface-3 text-muted')}>{t.count}</span>
          )}
        </button>
      ))}
    </div>
  )
}

export function Modal({ open, onClose, title, children, footer, width = 'max-w-md' }) {
  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" onMouseDown={onClose}>
      <div role="dialog" aria-modal="true" className={cx('w-full rounded-lg border border-line bg-surface shadow-2xl', width)} onMouseDown={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
          <h2 className="text-sm font-semibold">{title}</h2>
          <button onClick={onClose} className="rounded p-1 text-muted hover:bg-surface-3 hover:text-fg cursor-pointer" aria-label="Close"><X className="size-4" /></button>
        </div>
        <div className="px-5 py-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-line px-5 py-3">{footer}</div>}
      </div>
    </div>
  )
}

export function ProgressBar({ value, className, tone = 'accent' }) {
  const v = Math.max(0, Math.min(100, value || 0))
  return (
    <div className={cx('h-1.5 w-full overflow-hidden rounded-full bg-surface-3', className)} role="progressbar" aria-valuenow={Math.round(v)} aria-valuemin={0} aria-valuemax={100}>
      <div className={cx('h-full rounded-full transition-[width]', { accent: 'bg-accent', success: 'bg-success', warning: 'bg-warning', danger: 'bg-danger' }[tone])} style={{ width: `${v}%` }} />
    </div>
  )
}

export function PageHeader({ title, description, actions }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 text-[13px] text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}
