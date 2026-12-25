import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { Bell, CheckCheck, Check } from 'lucide-react'
import { api } from '../lib/api'
import { useToast } from '../lib/toast'
import { EmptyState, LoadingBlock, PageHeader } from '../components/ui'
import { cn, fmtRelative } from '../lib/utils'

const KIND_STYLES: Record<string, string> = {
  sla: 'bg-red-50 text-red-600 dark:bg-red-950 dark:text-red-300',
  assignment: 'bg-brand-50 text-brand-600 dark:bg-brand-950 dark:text-brand-300',
  comment: 'bg-sky-50 text-sky-600 dark:bg-sky-950 dark:text-sky-300',
  resolution: 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-300',
  status: 'bg-amber-50 text-amber-600 dark:bg-amber-950 dark:text-amber-300',
}

export default function Notifications() {
  const navigate = useNavigate()
  const toast = useToast()
  const qc = useQueryClient()
  const [filter, setFilter] = useState<'all' | 'unread'>('all')

  const { data, isLoading } = useQuery({
    queryKey: ['notifications', filter],
    queryFn: () => api<any>('/notifications/', { params: { page_size: 50, is_read: filter === 'unread' ? 0 : undefined } }),
  })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['notifications'] })
    qc.invalidateQueries({ queryKey: ['notifications-mini'] })
    qc.invalidateQueries({ queryKey: ['notifications-unread'] })
  }

  const markAll = useMutation({
    mutationFn: () => api('/notifications/mark-all-read/', { method: 'POST' }),
    onSuccess: () => { toast.success('Toutes les notifications sont lues.'); invalidate() },
    onError: (e: any) => toast.error(e),
  })

  const markOne = async (n: any) => {
    if (!n.is_read) {
      try {
        await api(`/notifications/${n.id}/`, { method: 'PATCH', body: { is_read: true } })
        invalidate()
      } catch (e) { /* ignore */ }
    }
    if (n.link) navigate(n.link)
  }

  return (
    <div>
      <PageHeader
        title="Centre de notifications"
        subtitle="Alertes SLA, affectations, commentaires et mises à jour de vos tickets."
        actions={<button className="btn-secondary btn-sm" onClick={() => markAll.mutate()} disabled={markAll.isPending}><CheckCheck className="h-3.5 w-3.5" /> Tout marquer comme lu</button>}
      />

      <div className="mb-4 flex gap-1.5">
        <button onClick={() => setFilter('all')} className={`rounded-full px-3 py-1.5 text-xs font-medium ${filter === 'all' ? 'bg-brand-600 text-white' : 'border bg-white text-zinc-600 dark:bg-zinc-900 dark:text-zinc-300'}`}>Toutes</button>
        <button onClick={() => setFilter('unread')} className={`rounded-full px-3 py-1.5 text-xs font-medium ${filter === 'unread' ? 'bg-brand-600 text-white' : 'border bg-white text-zinc-600 dark:bg-zinc-900 dark:text-zinc-300'}`}>Non lues</button>
      </div>

      {isLoading && <LoadingBlock />}
      {data && (
        <div className="card overflow-hidden">
          {data.results.length === 0 ? (
            <EmptyState icon={<Bell className="h-5 w-5" />} title="Aucune notification" description={filter === 'unread' ? 'Vous êtes à jour !' : 'Vous recevrez ici les alertes liées à vos tickets.'} />
          ) : (
            <div className="divide-y">
              {data.results.map((n: any) => (
                <div key={n.id} className={cn('flex items-start gap-3 px-4 py-3 transition hover:bg-zinc-50 dark:hover:bg-zinc-800/40', !n.is_read && 'bg-brand-50/40 dark:bg-brand-950/20')}>
                  <span className={cn('mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg', KIND_STYLES[n.kind] || 'bg-zinc-100 text-zinc-500 dark:bg-zinc-800')}>
                    <Bell className="h-4 w-4" />
                  </span>
                  <button onClick={() => markOne(n)} className="min-w-0 flex-1 text-left">
                    <p className="flex items-center gap-2 text-sm font-medium">
                      {!n.is_read && <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-brand-500" />}
                      {n.title}
                    </p>
                    <p className="mt-0.5 text-sm text-zinc-600 dark:text-zinc-300">{n.message}</p>
                    <p className="mt-1 text-[11px] text-zinc-400">{fmtRelative(n.created_at)}{n.link ? ' · Cliquer pour ouvrir' : ''}</p>
                  </button>
                  {!n.is_read && (
                    <button className="btn-ghost btn-sm !px-2" onClick={() => markOne({ ...n, link: '' })} title="Marquer comme lue"><Check className="h-3.5 w-3.5" /></button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
