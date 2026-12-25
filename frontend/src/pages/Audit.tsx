import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ShieldCheck } from 'lucide-react'
import { api } from '../lib/api'
import { ErrorState, LoadingBlock, PageHeader, Pagination } from '../components/ui'
import { fmtDate } from '../lib/utils'

const ACTION_TONES: Record<string, string> = {
  'auth.login_failed': 'text-red-600',
  'auth.login': 'text-emerald-600',
  'user.': 'text-brand-600',
  'ticket.': 'text-sky-600',
  'sla': 'text-amber-600',
  'change.': 'text-violet-600',
}

export default function Audit() {
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['audit', search, page],
    queryFn: () => api<any>('/audit-logs/', { params: { search: search || undefined, page, page_size: 25, ordering: '-created_at' } }),
  })

  const logs = data?.results || []

  return (
    <div>
      <PageHeader title="Administration & audit" subtitle="Journalisation des actions sensibles : connexions, tickets, utilisateurs, SLA, actifs, changements." />

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="card flex items-center gap-3 p-4">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600 dark:bg-brand-950 dark:text-brand-300"><ShieldCheck className="h-5 w-5" /></span>
          <div><p className="text-xs text-zinc-500">Entrées journalisées</p><p className="text-lg font-semibold">{data?.count ?? '—'}</p></div>
        </div>
        <div className="card p-4 text-xs text-zinc-500 sm:col-span-2">
          <p className="mb-1 font-semibold text-zinc-700 dark:text-zinc-300">Documentation API</p>
          Le schéma OpenAPI est disponible sur <a className="link" href="/api/docs/" target="_blank" rel="noreferrer">/api/docs/</a> (Swagger UI) et le schéma brut sur <a className="link" href="/api/schema/" target="_blank" rel="noreferrer">/api/schema/</a>. Healthcheck : <code className="rounded bg-zinc-100 px-1 dark:bg-zinc-800">/api/v1/health/</code>.
        </div>
      </div>

      <div className="my-4">
        <input className="input h-9 max-w-md" placeholder="Filtrer (action, type d'entité, identifiant, email)…" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1) }} />
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger le journal d'audit." onRetry={() => refetch()} />}

      {data && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead><tr><th>Date</th><th>Utilisateur</th><th>Action</th><th>Entité</th><th>Détail</th><th>IP</th></tr></thead>
              <tbody>
                {logs.map((l: any) => {
                  const tone = Object.entries(ACTION_TONES).find(([k]) => l.action.startsWith(k))?.[1] || 'text-zinc-600 dark:text-zinc-300'
                  return (
                    <tr key={l.id}>
                      <td className="whitespace-nowrap text-xs text-zinc-500">{fmtDate(l.created_at)}</td>
                      <td className="text-xs">
                        <span className="font-medium">{l.user_name || 'Système'}</span>
                        {l.user_email && <span className="block text-zinc-400">{l.user_email}</span>}
                      </td>
                      <td className={`whitespace-nowrap font-mono text-xs font-medium ${tone}`}>{l.action}</td>
                      <td className="font-mono text-xs text-zinc-500">{l.entity_type}{l.entity_id ? `:${l.entity_id}` : ''}</td>
                      <td className="max-w-[320px] truncate font-mono text-[11px] text-zinc-500" title={JSON.stringify(l.detail)}>{Object.keys(l.detail || {}).length ? JSON.stringify(l.detail) : '—'}</td>
                      <td className="whitespace-nowrap text-xs text-zinc-400">{l.ip || '—'}</td>
                    </tr>
                  )
                })}
                {logs.length === 0 && <tr><td colSpan={6} className="py-10 text-center text-zinc-500">Aucune entrée.</td></tr>}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={25} count={data.count} onChange={setPage} />
        </div>
      )}
    </div>
  )
}
