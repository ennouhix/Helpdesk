import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Clock, Plus, UserCheck, Users } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useUsersList } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Avatar, Badge, EmptyState, ErrorState, Field, LoadingBlock, Modal, PageHeader, StatCard, StatusBadge } from '../components/ui'
import { fmtDate, PRIORITY_LABELS, ROLE_LABELS } from '../lib/utils'

const AVAILABILITY: Record<string, string> = { available: 'Disponible', busy: 'Occupé', away: 'Absent' }

export default function Agents() {
  const { hasPerm } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const [createOpen, setCreateOpen] = useState(false)
  const [newUserId, setNewUserId] = useState('')
  const [newLevel, setNewLevel] = useState('N1')
  const [newMax, setNewMax] = useState(15)

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['agents-profiles'],
    queryFn: () => api<any>('/agents/', { params: { page_size: 100 } }),
  })
  const users = useUsersList()
  const { data: queue } = useQuery({
    queryKey: ['queue-unassigned'],
    queryFn: () => api<any>('/tickets/', { params: { unassigned: 1, page_size: 6, ordering: 'created_at', exclude_merged: 1 } }),
  })

  const profiles = data?.results || []
  const existingUserIds = new Set(profiles.map((p: any) => p.user.id))
  const candidates = (users.data || []).filter((u: any) => u.is_active && !existingUserIds.has(u.id))

  const patchProfile = useMutation({
    mutationFn: ({ id, body }: { id: number; body: any }) => api(`/agents/${id}/`, { method: 'PATCH', body }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['agents-profiles'] })
      toast.success('Profil agent mis à jour.')
    },
    onError: (e: any) => toast.error(e),
  })

  const createProfile = useMutation({
    mutationFn: () => api('/agents/', { method: 'POST', body: { user_id: Number(newUserId), level: newLevel, max_open_tickets: Number(newMax) } }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['agents-profiles'] })
      qc.invalidateQueries({ queryKey: ['users-agents'] })
      toast.success('Agent ajouté.')
      setCreateOpen(false)
      setNewUserId('')
    },
    onError: (e: any) => toast.error(e),
  })

  const totalOpen = profiles.reduce((s: number, p: any) => s + (p.workload?.open || 0), 0)
  const available = profiles.filter((p: any) => p.availability === 'available').length
  const overloaded = profiles.filter((p: any) => (p.workload?.open || 0) >= p.max_open_tickets).length

  return (
    <div>
      <PageHeader
        title="Agents & charge de travail"
        subtitle="Disponibilités, niveaux de support, compétences et file d'attente."
        actions={
          hasPerm('agent.manage') && (
            <button className="btn-primary btn-sm" onClick={() => setCreateOpen(true)}><Plus className="h-3.5 w-3.5" /> Ajouter un agent</button>
          )
        }
      />

      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Agents" value={profiles.length} icon={<Users className="h-4 w-4" />} />
        <StatCard label="Disponibles" value={available} tone="green" icon={<UserCheck className="h-4 w-4" />} />
        <StatCard label="Tickets ouverts assignés" value={totalOpen} tone="amber" icon={<Clock className="h-4 w-4" />} />
        <StatCard label="Agents en surcharge" value={overloaded} tone="red" hint="charge ≥ capacité max" />
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger les agents." onRetry={() => refetch()} />}

      {data && (
        <div className="grid gap-5 xl:grid-cols-3">
          <div className="card overflow-hidden xl:col-span-2">
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr><th>Agent</th><th>Niveau</th><th>Disponibilité</th><th>Charge</th><th>Compétences</th></tr>
                </thead>
                <tbody>
                  {profiles.map((p: any) => {
                    const open = p.workload?.open || 0
                    const pct = Math.min(100, Math.round((open / Math.max(1, p.max_open_tickets)) * 100))
                    return (
                      <tr key={p.id}>
                        <td>
                          <div className="flex items-center gap-2.5">
                            <Avatar name={p.user.name} />
                            <div>
                              <p className="font-medium text-zinc-900 dark:text-zinc-100">{p.user.name}</p>
                              <p className="text-xs text-zinc-500">{ROLE_LABELS[p.user.role] || p.user.role} · {p.user.email}</p>
                            </div>
                          </div>
                        </td>
                        <td>
                          <select
                            className="input h-8 w-20 text-xs"
                            value={p.level}
                            disabled={!hasPerm('agent.manage')}
                            onChange={(e) => patchProfile.mutate({ id: p.id, body: { level: e.target.value } })}
                          >
                            {['N1', 'N2', 'N3'].map((l) => <option key={l} value={l}>{l}</option>)}
                          </select>
                        </td>
                        <td>
                          <select
                            className="input h-8 w-32 text-xs"
                            value={p.availability}
                            onChange={(e) => patchProfile.mutate({ id: p.id, body: { availability: e.target.value } })}
                          >
                            {Object.entries(AVAILABILITY).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                          </select>
                        </td>
                        <td className="min-w-[150px]">
                          <div className="mb-1 flex items-center justify-between text-xs">
                            <span className="font-medium">{open} / {p.max_open_tickets}</span>
                            <span className="text-zinc-400">{pct}%</span>
                          </div>
                          <div className="h-1.5 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                            <div className={`h-full rounded-full ${pct >= 100 ? 'bg-red-500' : pct >= 75 ? 'bg-amber-500' : 'bg-emerald-500'}`} style={{ width: `${pct}%` }} />
                          </div>
                          <p className="mt-1 text-[11px] text-zinc-400">{p.workload?.resolved_total || 0} résolus au total</p>
                        </td>
                        <td>
                          <div className="flex max-w-[170px] flex-wrap gap-1">
                            {(p.skills || []).map((s: string) => <Badge key={s} tone="brand">{s}</Badge>)}
                            {(p.skills || []).length === 0 && <span className="text-xs text-zinc-400">—</span>}
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <div className="space-y-4">
            <div className="card p-4">
              <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold"><Clock className="h-4 w-4" /> File d'attente — non assignés</h3>
              {(queue?.results || []).length === 0 && <p className="text-sm text-zinc-500">Aucun ticket en attente d'affectation. 👌</p>}
              <div className="space-y-2">
                {(queue?.results || []).map((t: any) => (
                  <Link key={t.id} to={`/tickets/${t.id}`} className="block rounded-lg border px-3 py-2 transition hover:border-brand-300 hover:bg-brand-50/40 dark:hover:bg-brand-950/30">
                    <div className="flex items-center gap-2 text-xs">
                      <span className="font-mono font-medium text-zinc-500">{t.number}</span>
                      <StatusBadge status={t.status} />
                      <Badge tone={t.priority === 'critical' ? 'red' : t.priority === 'high' ? 'amber' : 'neutral'}>{PRIORITY_LABELS[t.priority]}</Badge>
                      <span className="ml-auto text-zinc-400">{fmtDate(t.created_at, false)}</span>
                    </div>
                    <p className="mt-1 line-clamp-1 text-sm font-medium">{t.title}</p>
                  </Link>
                ))}
              </div>
              <Link to="/tickets?assignee=unassigned" className="mt-3 block text-center text-xs font-medium text-brand-600 hover:underline">Voir tous les tickets non assignés</Link>
            </div>
            <div className="card p-4 text-xs text-zinc-500">
              <p className="mb-1 text-sm font-semibold text-zinc-800 dark:text-zinc-200">Affectation automatique</p>
              À la création d'un ticket, l'équipe par défaut de la catégorie est choisie, puis l'agent <strong>disponible</strong> le moins chargé de cette équipe est affecté si sa charge est inférieure à sa capacité maximale.
            </div>
          </div>
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Ajouter un profil agent"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setCreateOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={!newUserId || createProfile.isPending} onClick={() => createProfile.mutate()}>Ajouter</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Utilisateur" hint="Un utilisateur sans profil agent peut être promu agent N1." required>
            <select className="input" value={newUserId} onChange={(e) => setNewUserId(e.target.value)}>
              <option value="">— Sélectionner —</option>
              {candidates.map((u: any) => <option key={u.id} value={u.id}>{u.name} ({u.email}) — {ROLE_LABELS[u.role]}</option>)}
            </select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Niveau">
              <select className="input" value={newLevel} onChange={(e) => setNewLevel(e.target.value)}>
                {['N1', 'N2', 'N3'].map((l) => <option key={l} value={l}>{l}</option>)}
              </select>
            </Field>
            <Field label="Capacité max (tickets ouverts)">
              <input type="number" min={1} max={100} className="input" value={newMax} onChange={(e) => setNewMax(Number(e.target.value))} />
            </Field>
          </div>
        </div>
      </Modal>
    </div>
  )
}
