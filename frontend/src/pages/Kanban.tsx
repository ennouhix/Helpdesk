import { useMemo, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { AlertTriangle, Clock, GripVertical, Plus, Search } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useToast } from '../lib/toast'
import { Avatar, LoadingBlock, PageHeader, PriorityBadge, TypeBadge } from '../components/ui'
import { cn, fmtDate, STATUS_LABELS } from '../lib/utils'

const COLUMNS = ['new', 'open', 'in_progress', 'pending', 'resolved', 'closed']

export default function Kanban() {
  const { user, hasPerm } = useAuth()
  const qc = useQueryClient()
  const toast = useToast()
  const [scope, setScope] = useState<'all' | 'mine' | 'unassigned'>('all')
  const [search, setSearch] = useState('')
  const [dragging, setDragging] = useState<any>(null)
  const [overCol, setOverCol] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<number | null>(null)

  const { data, isLoading, refetch } = useQuery({
    queryKey: ['kanban', scope],
    queryFn: () => api<any>('/tickets/', {
      params: {
        page_size: 200, exclude_merged: 1, ordering: 'priority,created_at',
        assignee: scope === 'mine' ? user?.id : scope === 'unassigned' ? 'unassigned' : undefined,
      },
    }),
  })

  const tickets = useMemo(() => {
    const list = data?.results || []
    const q = search.trim().toLowerCase()
    return q ? list.filter((t: any) => `${t.number} ${t.title}`.toLowerCase().includes(q)) : list
  }, [data, search])

  const byStatus = useMemo(() => {
    const map: Record<string, any[]> = {}
    COLUMNS.forEach((c) => (map[c] = []))
    tickets.forEach((t: any) => { if (map[t.status]) map[t.status].push(t) })
    return map
  }, [tickets])

  const move = async (ticket: any, target: string) => {
    if (!ticket || ticket.status === target || busyId) return
    if (!hasPerm('ticket.transition') && !hasPerm('ticket.reopen')) {
      toast.toast("Votre rôle ne permet pas de changer le statut de ce ticket.", 'error')
      return
    }
    if ((ticket.status === 'resolved' || ticket.status === 'closed') && target !== 'open' && !hasPerm('ticket.transition')) {
      toast.toast("Seul un agent peut effectuer cette transition.", 'error')
      return
    }
    setBusyId(ticket.id)
    try {
      await api(`/tickets/${ticket.id}/transition/`, { method: 'POST', body: { status: target } })
      toast.success(`${ticket.number} → ${STATUS_LABELS[target]}`)
      await qc.invalidateQueries({ queryKey: ['kanban'] })
    } catch (e) {
      toast.error(e)
      refetch()
    } finally {
      setBusyId(null)
      setDragging(null)
      setOverCol(null)
    }
  }

  return (
    <div>
      <PageHeader
        title="Kanban des tickets"
        subtitle="Glissez-déposez les cartes pour faire avancer les tickets dans le workflow."
        actions={hasPerm('ticket.create') ? <Link to="/tickets/nouveau" className="btn-primary btn-sm"><Plus className="h-3.5 w-3.5" /> Nouveau ticket</Link> : undefined}
      />

      <div className="mb-4 flex flex-wrap items-center gap-2.5">
        <div className="flex rounded-lg border bg-white p-0.5 dark:bg-zinc-900">
          {([['all', 'Tous'], ['mine', 'Mes tickets'], ['unassigned', 'Non assignés']] as const).map(([v, l]) => (
            <button key={v} onClick={() => setScope(v)} className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${scope === v ? 'bg-brand-600 text-white' : 'text-zinc-600 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-800'}`}>
              {l}
            </button>
          ))}
        </div>
        <div className="relative min-w-[200px] flex-1 sm:max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
          <input className="input h-9 pl-9" placeholder="Filtrer par n° ou titre…" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <span className="text-xs text-zinc-500">{tickets.length} ticket{tickets.length > 1 ? 's' : ''} affiché{tickets.length > 1 ? 's' : ''}</span>
      </div>

      {isLoading && <LoadingBlock />}
      <div className="flex gap-3 overflow-x-auto pb-4">
        {COLUMNS.map((col) => (
          <div
            key={col}
            onDragOver={(e) => { e.preventDefault(); setOverCol(col) }}
            onDragLeave={() => setOverCol((c) => (c === col ? null : c))}
            onDrop={(e) => { e.preventDefault(); move(dragging, col) }}
            className={cn(
              'flex w-[270px] shrink-0 flex-col rounded-xl border bg-zinc-100/70 p-2 transition dark:bg-zinc-900/60',
              overCol === col && 'border-brand-400 bg-brand-50/60 ring-2 ring-brand-500/20 dark:bg-brand-950/30',
            )}
          >
            <div className="mb-2 flex items-center justify-between px-1.5 py-1">
              <span className="text-xs font-semibold uppercase tracking-wide text-zinc-600 dark:text-zinc-300">{STATUS_LABELS[col]}</span>
              <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-medium text-zinc-500 shadow-sm dark:bg-zinc-800">{byStatus[col].length}</span>
            </div>
            <div className="flex max-h-[calc(100vh-260px)] min-h-[80px] flex-col gap-2 overflow-y-auto pr-0.5">
              {byStatus[col].length === 0 && (
                <p className="rounded-lg border border-dashed px-3 py-5 text-center text-[11px] text-zinc-400">Déposez un ticket ici</p>
              )}
              {byStatus[col].map((t: any) => (
                <div
                  key={t.id}
                  draggable={!busyId}
                  onDragStart={() => setDragging(t)}
                  onDragEnd={() => { setOverCol(null) }}
                  className={cn(
                    'group cursor-grab rounded-lg border bg-white p-3 shadow-sm transition hover:shadow-md active:cursor-grabbing dark:bg-zinc-900',
                    busyId === t.id && 'opacity-50',
                  )}
                >
                  <div className="flex items-start justify-between gap-1.5">
                    <Link to={`/tickets/${t.id}`} className="flex items-center gap-1 font-mono text-[11px] font-medium text-zinc-500 hover:text-brand-600">
                      <GripVertical className="h-3 w-3 text-zinc-300" /> {t.number}
                    </Link>
                    {t.is_overdue && <span title="SLA dépassé"><AlertTriangle className="h-3.5 w-3.5 text-red-500" /></span>}
                  </div>
                  <Link to={`/tickets/${t.id}`} className="mt-1 block text-[13px] font-medium leading-snug text-zinc-900 hover:text-brand-600 dark:text-zinc-100">
                    {t.title}
                  </Link>
                  <div className="mt-2 flex flex-wrap items-center gap-1.5">
                    <PriorityBadge priority={t.priority} />
                    <TypeBadge type={t.type} />
                  </div>
                  <div className="mt-2.5 flex items-center justify-between border-t pt-2 text-[11px] text-zinc-500">
                    <span className="flex items-center gap-1.5 truncate">
                      <Avatar name={t.assignee?.name} size="sm" />
                      <span className="truncate">{t.assignee?.name || 'Non assigné'}</span>
                    </span>
                    {t.resolved_at || t.status === 'closed' ? (
                      <span>{fmtDate(t.updated_at, false)}</span>
                    ) : t.resolution_due_at ? (
                      <span className={cn('flex items-center gap-1 whitespace-nowrap', t.is_overdue && 'font-medium text-red-600')}>
                        <Clock className="h-3 w-3" /> {fmtDate(t.resolution_due_at)}
                      </span>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
