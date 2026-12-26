import { type ReactNode, useEffect } from 'react'
import { ChevronLeft, ChevronRight, Inbox, Loader2, X } from 'lucide-react'
import { cn, initials, PRIORITY_LABELS, STATUS_LABELS, TYPE_LABELS } from '../lib/utils'

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn('h-5 w-5 animate-spin text-brand-600 dark:text-brand-400', className)} />
}

export function LoadingBlock({ label = 'Chargement…' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2.5 py-16 text-sm text-zinc-500 dark:text-zinc-400">
      <Spinner className="h-4 w-4" /> {label}
    </div>
  )
}

type Tone = 'neutral' | 'brand' | 'green' | 'amber' | 'red' | 'blue' | 'purple' | 'orange'

const TONES: Record<Tone, string> = {
  neutral: 'bg-zinc-100 text-zinc-700 ring-zinc-200/80 dark:bg-zinc-800 dark:text-zinc-300 dark:ring-zinc-700',
  brand: 'bg-brand-50 text-brand-700 ring-brand-200/80 dark:bg-brand-950 dark:text-brand-300 dark:ring-brand-800',
  green: 'bg-emerald-50 text-emerald-700 ring-emerald-200/80 dark:bg-emerald-950 dark:text-emerald-300 dark:ring-emerald-800',
  amber: 'bg-amber-50 text-amber-800 ring-amber-200/80 dark:bg-amber-950 dark:text-amber-300 dark:ring-amber-800',
  red: 'bg-red-50 text-red-700 ring-red-200/80 dark:bg-red-950 dark:text-red-300 dark:ring-red-800',
  blue: 'bg-sky-50 text-sky-700 ring-sky-200/80 dark:bg-sky-950 dark:text-sky-300 dark:ring-sky-800',
  purple: 'bg-violet-50 text-violet-700 ring-violet-200/80 dark:bg-violet-950 dark:text-violet-300 dark:ring-violet-800',
  orange: 'bg-orange-50 text-orange-700 ring-orange-200/80 dark:bg-orange-950 dark:text-orange-300 dark:ring-orange-800',
}

const TONE_DOT: Record<Tone, string> = {
  neutral: 'bg-zinc-400',
  brand: 'bg-brand-500',
  green: 'bg-emerald-500',
  amber: 'bg-amber-500',
  red: 'bg-red-500',
  blue: 'bg-sky-500',
  purple: 'bg-violet-500',
  orange: 'bg-orange-500',
}

export function Badge({
  children, tone = 'neutral', className, dot = false,
}: {
  children: ReactNode
  tone?: Tone
  className?: string
  dot?: boolean
}) {
  return (
    <span className={cn('inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium leading-4 ring-1 ring-inset', TONES[tone], className)}>
      {dot && <span className={cn('h-1.5 w-1.5 rounded-full', TONE_DOT[tone])} />}
      {children}
    </span>
  )
}

const STATUS_TONES: Record<string, Tone> = {
  new: 'brand', qualification: 'purple', open: 'blue', assigned: 'blue',
  in_progress: 'amber', pending: 'orange', resolved: 'green', closed: 'neutral',
  draft: 'neutral', assessment: 'blue', pending_approval: 'amber', approved: 'green', rejected: 'red',
  scheduled: 'purple', completed: 'green', failed: 'red', cancelled: 'neutral',
  identified: 'blue', investigating: 'amber', known_error: 'purple', workaround: 'orange',
}

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  return (
    <Badge tone={STATUS_TONES[status] || 'neutral'} dot>
      {label || STATUS_LABELS[status] || status}
    </Badge>
  )
}

const PRIORITY_TONES: Record<string, Tone> = { low: 'neutral', normal: 'blue', high: 'amber', critical: 'red' }

export function PriorityBadge({ priority, label }: { priority: string; label?: string }) {
  return (
    <Badge tone={PRIORITY_TONES[priority] || 'neutral'}>
      {label || PRIORITY_LABELS[priority] || priority}
    </Badge>
  )
}

const TYPE_TONES: Record<string, Tone> = { incident: 'red', request: 'blue', problem: 'purple', change: 'amber' }

export function TypeBadge({ type }: { type: string }) {
  return <Badge tone={TYPE_TONES[type] || 'neutral'}>{TYPE_LABELS[type] || type}</Badge>
}

export function Avatar({ name, size = 'md', className }: { name?: string | null; size?: 'sm' | 'md' | 'lg'; className?: string }) {
  return (
    <span
      title={name || undefined}
      className={cn(
        'inline-flex shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-brand-100 to-brand-200 font-semibold text-brand-800 ring-1 ring-inset ring-brand-300/40 dark:from-brand-900 dark:to-brand-950 dark:text-brand-200 dark:ring-brand-800',
        size === 'sm' && 'h-6 w-6 text-[10px]',
        size === 'md' && 'h-8 w-8 text-xs',
        size === 'lg' && 'h-11 w-11 text-sm',
        className,
      )}
    >
      {initials(name)}
    </span>
  )
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-[22px] font-semibold leading-tight tracking-tight text-zinc-900 dark:text-zinc-50">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-[13px] text-zinc-500 dark:text-zinc-400">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function EmptyState({ title, description, action, icon }: { title: string; description?: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-16 text-center">
      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-dashed border-zinc-300 bg-zinc-50 text-zinc-400 dark:border-zinc-700 dark:bg-zinc-800/50 dark:text-zinc-500">
        {icon || <Inbox className="h-5 w-5" />}
      </div>
      <p className="text-[15px] font-semibold text-zinc-800 dark:text-zinc-100">{title}</p>
      {description && <p className="mt-1 max-w-sm text-sm text-zinc-500 dark:text-zinc-400">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function Modal({
  open, onClose, title, children, footer, size = 'md',
}: {
  open: boolean
  onClose: () => void
  title: string
  children: ReactNode
  footer?: ReactNode
  size?: 'sm' | 'md' | 'lg' | 'xl'
}) {
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  }, [open, onClose])

  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-ink/50 p-4 backdrop-blur-sm sm:items-center" onMouseDown={onClose}>
      <div
        className={cn(
          'my-auto w-full rounded-2xl border bg-white shadow-pop animate-fade-in dark:bg-zinc-900',
          size === 'sm' && 'max-w-sm', size === 'md' && 'max-w-lg', size === 'lg' && 'max-w-2xl', size === 'xl' && 'max-w-4xl',
        )}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b px-5 py-4">
          <h2 className="text-[15px] font-semibold tracking-tight">{title}</h2>
          <button onClick={onClose} className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200" aria-label="Fermer">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="max-h-[75vh] overflow-y-auto px-5 py-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 rounded-b-2xl border-t bg-zinc-50/60 px-5 py-3.5 dark:bg-zinc-800/30">{footer}</div>}
      </div>
    </div>
  )
}

export function Field({ label, children, hint, required }: { label: string; children: ReactNode; hint?: string; required?: boolean }) {
  return (
    <label className="block">
      <span className="label">
        {label} {required && <span className="text-red-500">*</span>}
      </span>
      {children}
      {hint && <span className="mt-1 block text-xs text-zinc-400 dark:text-zinc-500">{hint}</span>}
    </label>
  )
}

export function Tabs({ tabs, value, onChange }: { tabs: { key: string; label: string }[]; value: string; onChange: (key: string) => void }) {
  return (
    <div className="mb-4 inline-flex max-w-full gap-1 overflow-x-auto rounded-xl border bg-white p-1 shadow-xs dark:bg-zinc-900">
      {tabs.map((t) => (
        <button
          key={t.key}
          onClick={() => onChange(t.key)}
          className={cn(
            'whitespace-nowrap rounded-lg px-3.5 py-1.5 text-sm font-medium transition',
            value === t.key
              ? 'bg-brand-600 text-white shadow-xs'
              : 'text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100',
          )}
        >
          {t.label}
        </button>
      ))}
    </div>
  )
}

export function Pagination({ page, pageSize, count, onChange }: { page: number; pageSize: number; count: number; onChange: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(count / pageSize))
  if (count <= pageSize) return null
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-t bg-zinc-50/50 px-4 py-3 text-xs text-zinc-500 dark:bg-zinc-800/20">
      <span className="tabular-nums">
        {count} résultat{count > 1 ? 's' : ''} · page {page} / {pages}
      </span>
      <div className="flex items-center gap-1.5">
        <button className="btn-secondary btn-sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          <ChevronLeft className="h-4 w-4" /> Précédent
        </button>
        <button className="btn-secondary btn-sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>
          Suivant <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('skeleton', className)} />
}

export function StatCard({
  label, value, hint, icon, tone = 'brand',
}: {
  label: string
  value: ReactNode
  hint?: string
  icon?: ReactNode
  tone?: Tone
}) {
  return (
    <div className="group relative overflow-hidden rounded-2xl border border-zinc-200/80 bg-white p-4 shadow-card transition hover:border-zinc-300 hover:shadow-pop dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-700">
      <div className="flex items-start justify-between gap-2">
        <p className="text-[11px] font-semibold uppercase tracking-[0.07em] text-zinc-500 dark:text-zinc-400">{label}</p>
        {icon && (
          <span className={cn('flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ring-1 ring-inset', TONES[tone])}>
            {icon}
          </span>
        )}
      </div>
      <p className="stat-value mt-3">{value}</p>
      {hint && <p className="mt-1.5 text-xs leading-snug text-zinc-500 dark:text-zinc-400">{hint}</p>}
    </div>
  )
}

export function ProgressBar({
  value, tone = 'brand', className,
}: {
  value: number | null
  tone?: 'brand' | 'green' | 'amber' | 'red' | 'neutral'
  className?: string
}) {
  const pct = Math.max(0, Math.min(100, value ?? 0))
  const colors: Record<string, string> = {
    brand: 'bg-brand-500', green: 'bg-emerald-500', amber: 'bg-amber-500', red: 'bg-red-500', neutral: 'bg-zinc-300 dark:bg-zinc-600',
  }
  return (
    <div className={cn('h-1.5 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800', className)}>
      <div className={cn('h-full rounded-full transition-all', colors[tone])} style={{ width: `${pct}%` }} />
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="card p-6 text-center">
      <p className="text-sm font-medium text-red-600 dark:text-red-400">{message}</p>
      {onRetry && (
        <button className="btn-secondary btn-sm mt-3" onClick={onRetry}>
          Réessayer
        </button>
      )}
    </div>
  )
}
