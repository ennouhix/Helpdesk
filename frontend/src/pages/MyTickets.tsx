import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { FilePlus2, Plus } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { EmptyState, ErrorState, LoadingBlock, PageHeader, Pagination, PriorityBadge, StatusBadge, TypeBadge } from '../components/ui'
import { fmtDate, TYPE_LABELS } from '../lib/utils'

export default function MyTickets() {
  const { user, hasPerm } = useAuth()
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState('')
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['my-tickets', page, status],
    queryFn: () => api<any>('/tickets/', { params: { mine: 1, page, page_size: 15, status: status || undefined, ordering: '-updated_at' } }),
  })

  return (
    <div>
      <PageHeader
        title="Mes tickets"
        subtitle="Les tickets que vous avez créés ou qui vous sont affectés."
        actions={
          hasPerm('ticket.create') ? (
            <Link to="/tickets/nouveau" className="btn-primary btn-sm"><Plus className="h-3.5 w-3.5" /> Nouveau ticket</Link>
          ) : undefined
        }
      />

      <div className="mb-4 flex flex-wrap gap-2">
        {[
          ['', 'Tous'],
          ['new,open,in_progress,pending', 'En cours'],
          ['resolved', 'Résolus'],
          ['closed', 'Fermés'],
        ].map(([value, label]) => (
          <button
            key={label}
            onClick={() => { setStatus(value); setPage(1) }}
            className={`rounded-full px-3 py-1.5 text-xs font-medium transition ${status === value ? 'bg-brand-600 text-white' : 'border bg-white text-zinc-600 hover:bg-zinc-50 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800'}`}
          >
            {label}
          </button>
        ))}
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger vos tickets." onRetry={() => refetch()} />}
      {data && (
        <div className="card overflow-hidden">
          {data.results.length === 0 ? (
            <EmptyState
              title="Aucun ticket"
              description="Vos tickets apparaîtront ici après leur création."
              action={<Link to="/tickets/nouveau" className="btn-primary btn-sm"><FilePlus2 className="h-3.5 w-3.5" /> Créer un ticket</Link>}
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="table-base">
                  <thead>
                    <tr>
                      <th>N°</th><th>Titre</th><th>Type</th><th>Priorité</th><th>Statut</th>
                      <th>{user?.role === 'requester' ? 'Agent' : 'Demandeur'}</th><th>Créé le</th><th>Mis à jour</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.results.map((t: any) => (
                      <tr key={t.id} className="cursor-pointer" onClick={() => navigate(`/tickets/${t.id}`)}>
                        <td className="font-mono text-xs font-medium text-zinc-600 dark:text-zinc-300">{t.number}</td>
                        <td className="max-w-[320px]">
                          <Link to={`/tickets/${t.id}`} onClick={(e) => e.stopPropagation()} className="line-clamp-1 font-medium text-zinc-900 hover:text-brand-600 dark:text-zinc-100">
                            {t.title}
                          </Link>
                          <span className="text-xs text-zinc-500">{t.category_name || 'Sans catégorie'}</span>
                        </td>
                        <td><TypeBadge type={t.type} /></td>
                        <td><PriorityBadge priority={t.priority} /></td>
                        <td><StatusBadge status={t.status} /></td>
                        <td className="text-xs text-zinc-600 dark:text-zinc-300">
                          {user?.role === 'requester' ? (t.assignee?.name || '—') : (t.requester?.name || '—')}
                        </td>
                        <td className="whitespace-nowrap text-xs text-zinc-500">{fmtDate(t.created_at, false)}</td>
                        <td className="whitespace-nowrap text-xs text-zinc-500">{fmtDate(t.updated_at, false)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={page} pageSize={15} count={data.count} onChange={setPage} />
            </>
          )}
        </div>
      )}
    </div>
  )
}
