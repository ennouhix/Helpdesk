import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AlertTriangle, Columns3, List, Plus, RotateCcw, Search, SlidersHorizontal, Table2 } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useAgents, useCategories, useTeams } from '../lib/hooks'
import { Avatar, Badge, EmptyState, ErrorState, LoadingBlock, PageHeader, Pagination, PriorityBadge, StatusBadge, TypeBadge } from '../components/ui'
import { cn, fmtDate, PRIORITY_LABELS, STATUS_LABELS, TYPE_LABELS } from '../lib/utils'

const QUICK_STATUS: { value: string; label: string }[] = [
  { value: '', label: 'Tous' },
  { value: 'new,qualification,open,assigned,in_progress,pending', label: 'Actifs' },
  { value: 'new', label: 'Nouveaux' },
  { value: 'qualification', label: 'Qualification' },
  { value: 'assigned', label: 'Assignés' },
  { value: 'in_progress', label: 'En cours' },
  { value: 'pending', label: 'En attente' },
  { value: 'resolved', label: 'Résolus' },
  { value: 'closed', label: 'Fermés' },
]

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
    is_major: sp.get('is_major') || '',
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
    is_major: filters.is_major === '1' ? 'true' : undefined,
  }

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['tickets', params],
    queryFn: () => api<any>('/tickets/', { params }),
  })

  const activeFilters = [filters.priority, filters.type, filters.team, filters.assignee, filters.category, filters.overdue, filters.is_major, filters.search].filter(Boolean).length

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
        subtitle="Recherche multicritère, files de travail et vues tableau / liste."
        actions={
          <>
            <div className="flex rounded-lg border bg-white p-0.5 shadow-xs dark:bg-zinc-900">
              <button onClick={() => setView('table')} className={`rounded-md p-1.5 transition ${view === 'table' ? 'bg-brand-50 text-brand-700 dark:bg-brand-950 dark:text-brand-300' : 'text-zinc-400 hover:text-zinc-700'}`} title="Vue tableau"><Table2 className="h-4 w-4" /></button>
              <button onClick={() => setView('list')} className={`rounded-md p-1.5 transition ${view === 'list' ? 'bg-brand-50 text-brand-700 dark:bg-brand-950 dark:text-brand-300' : 'text-zinc-400 hover:text-zinc-700'}`} title="Vue liste"><List className="h-4 w-4" /></button>
            </div>
            <Link to="/kanban" className="btn-secondary btn-sm h-9"><Columns3 className="h-3.5 w-3.5" /> Kanban</Link>
            {hasPerm('ticket.create') && <Link to="/tickets/nouveau" className="btn-primary btn-sm h-9"><Plus className="h-3.5 w-3.5" /> Nouveau</Link>}
          </>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-1.5">
        {QUICK_STATUS.map((q) => {
          const active = filters.status === q.value
          return (
            <button
              key={q.label}
              onClick={() => setFilter('status', q.value)}
              className={cn(
                'chip',
                active
                  ? 'border-brand-600 bg-brand-600 text-white shadow-xs'
                  : 'border-zinc-200 bg-white text-zinc-600 hover:border-brand-300 hover:text-brand-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300',
              )}
            >
              {q.label}
            </button>
          )
        })}
        <button
          onClick={() => setFilter('overdue', filters.overdue === '1' ? '' : '1')}
          className={cn(
            'chip',
            filters.overdue === '1'
              ? 'border-red-600 bg-red-600 text-white shadow-xs'
              : 'border-zinc-200 bg-white text-zinc-600 hover:border-red-300 hover:text-red-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300',
          )}
        >
          <AlertTriangle className="h-3 w-3" /> SLA dépassé
        </button>
        <button
          onClick={() => setFilter('is_major', filters.is_major === '1' ? '' : '1')}
          className={cn(
            'chip',
            filters.is_major === '1'
              ? 'border-red-600 bg-red-600 text-white shadow-xs'
              : 'border-zinc-200 bg-white text-zinc-600 hover:border-red-300 hover:text-red-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300',
          )}
        >
          <AlertTriangle className="h-3 w-3" /> Incidents majeurs
        </button>
        {activeFilters > 0 && (
          <button className="ml-auto inline-flex items-center gap-1 px-2 py-1 text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200" onClick={reset}>
            <RotateCcw className="h-3 w-3" /> Réinitialiser
          </button>
        )}
      </div>

      <div className="card mb-4 p-3.5">
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-12">
          <form onSubmit={submitSearch} className="relative sm:col-span-2 xl:col-span-4">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
            <input
              className="input h-9 pl-9"
              placeholder="Rechercher n°, titre, demandeur…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </form>
          <select className="input h-9 xl:col-span-2" value={filters.priority} onChange={(e) => setFilter('priority', e.target.value)} title="Priorité">
            <option value="">Toutes priorités</option>
            {Object.entries(PRIORITY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <select className="input h-9 xl:col-span-2" value={filters.type} onChange={(e) => setFilter('type', e.target.value)} title="Type">
            <option value="">Tous les types</option>
            {Object.entries(TYPE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <select className="input h-9 xl:col-span-2" value={filters.team} onChange={(e) => setFilter('team', e.target.value)} title="Équipe">
            <option value="">Toutes les équipes</option>
            {(teams.data || []).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
          <select className="input h-9 xl:col-span-2" value={filters.ordering} onChange={(e) => setFilter('ordering', e.target.value)} title="Tri">
            <option value="-created_at">Plus récents</option>
            <option value="created_at">Plus anciens</option>
            <option value="-updated_at">Mis à jour récemment</option>
            <option value="priority">Priorité</option>
            <option value="resolution_due_at">Échéance SLA</option>
          </select>
          <select className="input h-9 xl:col-span-2" value={filters.assignee} onChange={(e) => setFilter('assignee', e.target.value)} title="Agent">
            <option value="">Tous les agents</option>
            <option value="unassigned">Non assignés</option>
            {(agents.data || []).map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
          <select className="input h-9 xl:col-span-2" value={filters.category} onChange={(e) => setFilter('category', e.target.value)} title="Catégorie">
            <option value="">Toutes catégories</option>
            {(categories.data || []).filter((c: any) => !c.parent).map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <div className="flex items-center gap-2 text-xs text-zinc-500 xl:col-span-12">
            <SlidersHorizontal className="h-3.5 w-3.5" />
            {data ? <span><strong className="font-semibold text-zinc-700 dark:text-zinc-200">{data.count}</strong> ticket{data.count > 1 ? 's' : ''} correspond{data.count > 1 ? 'ent' : ''} aux critères</span> : <span>Chargement du compteur…</span>}
          </div>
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
              action={activeFilters > 0 || filters.status || filters.overdue ? <button className="btn-secondary btn-sm" onClick={reset}>Réinitialiser les filtres</button> : undefined}
            />
          ) : view === 'table' ? (
            <div className="overflow-x-auto">
              <table className="table-base min-w-[1140px]">
                <thead>
                  <tr>
                    <th>N°</th><th className="min-w-[230px]">Titre</th><th>Type</th><th>Priorité</th><th>Statut</th>
                    <th>Demandeur</th><th>Agent</th><th>Équipe</th><th>Créé le</th><th>SLA</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((t: any) => (
                    <tr key={t.id} className="cursor-pointer" onClick={() => navigate(`/tickets/${t.id}`)}>
                      <td className="whitespace-nowrap font-mono text-xs font-medium text-zinc-500 dark:text-zinc-400">{t.number}</td>
                      <td className="max-w-[320px]">
                        <Link to={`/tickets/${t.id}`} onClick={(e) => e.stopPropagation()} className="line-clamp-1 font-medium text-zinc-900 transition hover:text-brand-700 dark:text-zinc-100 dark:hover:text-brand-300">{t.title}</Link>
                        <span className="text-xs text-zinc-500">{t.category_name || 'Sans catégorie'}</span>
                      </td>
                      <td><div className="flex flex-wrap items-center gap-1"><TypeBadge type={t.type} />{t.is_major && <Badge tone="red">Majeur</Badge>}</div></td>
                      <td><PriorityBadge priority={t.priority} /></td>
                      <td><div className="flex flex-wrap items-center gap-1"><StatusBadge status={t.status} />{t.approval_status === 'pending' && <Badge tone="amber">À approuver</Badge>}</div></td>
                      <td className="whitespace-nowrap">
                        <span className="flex items-center gap-1.5 text-xs text-zinc-600 dark:text-zinc-300">
                          <Avatar name={t.requester?.name} size="sm" className="!h-5 !w-5 !text-[9px]" />
                          {t.requester?.name || '—'}
                        </span>
                      </td>
                      <td className="whitespace-nowrap text-xs text-zinc-600 dark:text-zinc-300">{t.assignee?.name || <span className="text-zinc-400">Non assigné</span>}</td>
                      <td className="whitespace-nowrap text-xs text-zinc-500">{t.team_name || '—'}</td>
                      <td className="whitespace-nowrap text-xs text-zinc-500">{fmtDate(t.created_at, false)}</td>
                      <td className="whitespace-nowrap">
                        {t.is_overdue
                          ? <span className="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700 ring-1 ring-inset ring-red-200/70 dark:bg-red-950 dark:text-red-300 dark:ring-red-900">Dépassé</span>
                          : t.resolved_at
                            ? <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-inset ring-emerald-200/70 dark:bg-emerald-950 dark:text-emerald-300 dark:ring-emerald-900">Conforme</span>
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
                <Link key={t.id} to={`/tickets/${t.id}`} className="flex flex-wrap items-center gap-3 px-4 py-3.5 transition hover:bg-brand-50/40 dark:hover:bg-brand-950/20">
                  <span className="w-20 font-mono text-xs font-medium text-zinc-500">{t.number}</span>
                  <div className="min-w-[200px] flex-1">
                    <p className="font-medium text-zinc-900 dark:text-zinc-100">{t.title}</p>
                    <p className="mt-0.5 text-xs text-zinc-500">{t.category_name || 'Sans catégorie'} · Demandé par {t.requester?.name} · {fmtDate(t.created_at, false)}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <TypeBadge type={t.type} />
                    {t.is_major && <Badge tone="red">Majeur</Badge>}
                    <PriorityBadge priority={t.priority} />
                    <StatusBadge status={t.status} />
                    {t.approval_status === 'pending' && <Badge tone="amber">À approuver</Badge>}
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
