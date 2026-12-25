import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AlertTriangle, Columns3, List, Plus, RotateCcw, Search, Table2 } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useAgents, useCategories, useTeams } from '../lib/hooks'
import { EmptyState, ErrorState, LoadingBlock, PageHeader, Pagination, PriorityBadge, StatusBadge, TypeBadge } from '../components/ui'
import { fmtDate, PRIORITY_LABELS, STATUS_LABELS, TYPE_LABELS } from '../lib/utils'

export default function Tickets() {
  const { hasPerm } = useAuth()
  const navigate = useNavigate()
  const [sp, setSp] = useSearchParams()
  const [view, setView] = useState<'table' | 'list'>('table')
  const [search, setSearch] = useState(sp.get('search') || '')
  const teams = useTeams()
  const categories = useCategories()
  const agents = useAgents()

  const filters = {
    search: sp.get('search') || '',
    status: sp.get('status') || '',
    priority: sp.get('priority') || '',
    type: sp.get('type') || '',
    team: sp.get('team') || '',
    assignee: sp.get('assignee') || '',
    category: sp.get('category') || '',
    overdue: sp.get('overdue') || '',
    ordering: sp.get('ordering') || '-created_at',
    page: Number(sp.get('page') || '1'),
  }

  const setFilter = (key: string, value: string) => {
    const next = new URLSearchParams(sp)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setSp(next, { replace: true })
  }

  useEffect(() => {
    setSearch(filters.search)
  }, [filters.search])

  const params: Record<string, any> = {
    page: filters.page,
    page_size: 20,
    ordering: filters.ordering,
    exclude_merged: 1,
    search: filters.search || undefined,
    status: filters.status || undefined,
    priority: filters.priority || undefined,
    type: filters.type || undefined,
    team: filters.team || undefined,
    assignee: filters.assignee || undefined,
    category: filters.category || undefined,
    overdue: filters.overdue === '1' ? 1 : undefined,
  }

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['tickets', params],
    queryFn: () => api<any>('/tickets/', { params }),
  })

  const activeFilters = [filters.status, filters.priority, filters.type, filters.team, filters.assignee, filters.category, filters.overdue, filters.search].filter(Boolean).length

  const submitSearch = (e: React.FormEvent) => {
    e.preventDefault()
    setFilter('search', search.trim())
  }

  const reset = () => {
    setSp(new URLSearchParams(), { replace: true })
    setSearch('')
  }

  return (
    <div>
      <PageHeader
        title="Tous les tickets"
        subtitle="Recherche multicritère, filtres avancés et vues tableau / liste."
        actions={
          <>
            <div className="flex rounded-lg border bg-white p-0.5 dark:bg-zinc-900">
              <button onClick={() => setView('table')} className={`rounded-md p-1.5 ${view === 'table' ? 'bg-zinc-100 text-brand-700 dark:bg-zinc-800' : 'text-zinc-500'}`} title="Vue tableau"><Table2 className="h-4 w-4" /></button>
              <button onClick={() => setView('list')} className={`rounded-md p-1.5 ${view === 'list' ? 'bg-zinc-100 text-brand-700 dark:bg-zinc-800' : 'text-zinc-500'}`} title="Vue liste"><List className="h-4 w-4" /></button>
            </div>
            <Link to="/kanban" className="btn-secondary btn-sm"><Columns3 className="h-3.5 w-3.5" /> Kanban</Link>
            {hasPerm('ticket.create') && <Link to="/tickets/nouveau" className="btn-primary btn-sm"><Plus className="h-3.5 w-3.5" /> Nouveau</Link>}
          </>
        }
      />

      <div className="card mb-4 p-3.5">
        <div className="flex flex-wrap items-end gap-2.5">
          <form onSubmit={submitSearch} className="relative min-w-[220px] flex-1">
            <span className="label">Recherche</span>
            <Search className="pointer-events-none absolute left-3 top-[31px] h-4 w-4 text-zinc-400" />
            <input className="input h-9 pl-9" placeholder="N°, titre, description, demandeur…" value={search} onChange={(e) => setSearch(e.target.value)} />
          </form>
          <div>
            <span className="label">Statut</span>
            <select className="input h-9 w-36" value={filters.status} onChange={(e) => setFilter('status', e.target.value)}>
              <option value="">Tous</option>
              <option value="new,open,in_progress,pending">Actifs (non résolus)</option>
              {Object.entries(STATUS_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Priorité</span>
            <select className="input h-9 w-32" value={filters.priority} onChange={(e) => setFilter('priority', e.target.value)}>
              <option value="">Toutes</option>
              {Object.entries(PRIORITY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Type</span>
            <select className="input h-9 w-36" value={filters.type} onChange={(e) => setFilter('type', e.target.value)}>
              <option value="">Tous</option>
              {Object.entries(TYPE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Équipe</span>
            <select className="input h-9 w-40" value={filters.team} onChange={(e) => setFilter('team', e.target.value)}>
              <option value="">Toutes</option>
              {(teams.data || []).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Agent</span>
            <select className="input h-9 w-40" value={filters.assignee} onChange={(e) => setFilter('assignee', e.target.value)}>
              <option value="">Tous</option>
              <option value="unassigned">Non assignés</option>
              {(agents.data || []).map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Catégorie</span>
            <select className="input h-9 w-40" value={filters.category} onChange={(e) => setFilter('category', e.target.value)}>
              <option value="">Toutes</option>
              {(categories.data || []).filter((c: any) => !c.parent).map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Tri</span>
            <select className="input h-9 w-40" value={filters.ordering} onChange={(e) => setFilter('ordering', e.target.value)}>
              <option value="-created_at">Plus récents</option>
              <option value="created_at">Plus anciens</option>
              <option value="-updated_at">Mis à jour récemment</option>
              <option value="priority">Priorité</option>
              <option value="resolution_due_at">Échéance SLA</option>
            </select>
          </div>
          <button
            className={`btn-secondary btn-sm mb-0.5 h-9 ${filters.overdue === '1' ? '!border-red-300 !bg-red-50 !text-red-700 dark:!bg-red-950' : ''}`}
            onClick={() => setFilter('overdue', filters.overdue === '1' ? '' : '1')}
            title="Filtrer les tickets en retard"
          >
            <AlertTriangle className="h-3.5 w-3.5" /> En retard
          </button>
          {activeFilters > 0 && (
            <button className="btn-ghost btn-sm mb-0.5 h-9" onClick={reset}><RotateCcw className="h-3.5 w-3.5" /> Réinitialiser</button>
          )}
        </div>
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger les tickets." onRetry={() => refetch()} />}

      {data && (
        <div className={`card overflow-hidden transition-opacity ${isFetching ? 'opacity-60' : ''}`}>
          {data.results.length === 0 ? (
            <EmptyState
              title="Aucun ticket trouvé"
              description="Modifiez vos filtres ou créez un nouveau ticket."
              action={activeFilters > 0 ? <button className="btn-secondary btn-sm" onClick={reset}>Réinitialiser les filtres</button> : undefined}
            />
          ) : view === 'table' ? (
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <th>N°</th><th>Titre</th><th>Type</th><th>Priorité</th><th>Statut</th>
                    <th>Demandeur</th><th>Agent</th><th>Équipe</th><th>Créé le</th><th>SLA</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((t: any) => (
                    <tr key={t.id} className="cursor-pointer" onClick={() => navigate(`/tickets/${t.id}`)}>
                      <td className="whitespace-nowrap font-mono text-xs font-medium text-zinc-600 dark:text-zinc-300">{t.number}</td>
                      <td className="max-w-[300px]">
                        <Link to={`/tickets/${t.id}`} onClick={(e) => e.stopPropagation()} className="line-clamp-1 font-medium text-zinc-900 hover:text-brand-600 dark:text-zinc-100">{t.title}</Link>
                        <span className="text-xs text-zinc-500">{t.category_name || 'Sans catégorie'}</span>
                      </td>
                      <td><TypeBadge type={t.type} /></td>
                      <td><PriorityBadge priority={t.priority} /></td>
                      <td><StatusBadge status={t.status} /></td>
                      <td className="whitespace-nowrap text-xs text-zinc-600 dark:text-zinc-300">{t.requester?.name || '—'}</td>
                      <td className="whitespace-nowrap text-xs text-zinc-600 dark:text-zinc-300">{t.assignee?.name || <span className="text-zinc-400">Non assigné</span>}</td>
                      <td className="whitespace-nowrap text-xs text-zinc-600 dark:text-zinc-300">{t.team_name || '—'}</td>
                      <td className="whitespace-nowrap text-xs text-zinc-500">{fmtDate(t.created_at, false)}</td>
                      <td className="whitespace-nowrap">
                        {t.is_overdue
                          ? <span className="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700 dark:bg-red-950 dark:text-red-300">Dépassé</span>
                          : t.resolved_at
                            ? <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">Conforme</span>
                            : t.resolution_due_at
                              ? <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-[11px] text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">{fmtDate(t.resolution_due_at)}</span>
                              : <span className="text-xs text-zinc-400">—</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="divide-y">
              {data.results.map((t: any) => (
                <Link key={t.id} to={`/tickets/${t.id}`} className="flex flex-wrap items-center gap-3 px-4 py-3 transition hover:bg-zinc-50 dark:hover:bg-zinc-800/50">
                  <span className="w-20 font-mono text-xs font-medium text-zinc-500">{t.number}</span>
                  <div className="min-w-[200px] flex-1">
                    <p className="font-medium text-zinc-900 dark:text-zinc-100">{t.title}</p>
                    <p className="text-xs text-zinc-500">{t.category_name || 'Sans catégorie'} · Demandé par {t.requester?.name} · {fmtDate(t.created_at, false)}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <TypeBadge type={t.type} />
                    <PriorityBadge priority={t.priority} />
                    <StatusBadge status={t.status} />
                    {t.is_overdue && <span className="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700 dark:bg-red-950 dark:text-red-300">SLA dépassé</span>}
                  </div>
                </Link>
              ))}
            </div>
          )}
          <Pagination page={filters.page} pageSize={20} count={data.count} onChange={(p) => setFilter('page', String(p))} />
        </div>
      )}
    </div>
  )
}
