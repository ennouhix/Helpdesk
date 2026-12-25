import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { BookOpen, CircleDot, Link2, Plus, Repeat, Search, Sparkles, Unlink } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useAgents, useCategories } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Badge, ErrorState, Field, LoadingBlock, Modal, PageHeader, PriorityBadge, StatusBadge } from '../components/ui'
import { fmtDate, PRIORITY_LABELS, PROBLEM_STATUS_LABELS } from '../lib/utils'

export default function Problems() {
  const { hasPerm } = useAuth()
  const canManage = hasPerm('problem.manage')
  const toast = useToast()
  const qc = useQueryClient()
  const categories = useCategories()
  const agents = useAgents()

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<any>(null)
  const [detail, setDetail] = useState<any>(null)
  const [recurringOpen, setRecurringOpen] = useState(false)
  const [ticketSearch, setTicketSearch] = useState('')
  const [form, setForm] = useState<any>({ title: '', description: '', priority: 'normal', category: '', owner_id: '', root_cause: '', workaround: '', permanent_fix: '' })
  const [detailForm, setDetailForm] = useState<any>({})

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['problems', search, statusFilter],
    queryFn: () => api<any>('/problems/', { params: { search: search || undefined, status: statusFilter || undefined, page_size: 50 } }),
  })
  const ticketLookup = useQuery({
    queryKey: ['problem-ticket-search', ticketSearch],
    queryFn: () => api<any>('/tickets/', { params: { search: ticketSearch, page_size: 6, exclude_merged: 1 } }),
    enabled: ticketSearch.trim().length > 1,
  })
  const recurring = useQuery({
    queryKey: ['recurring'],
    queryFn: () => api<any>('/problems/recurring/'),
    enabled: recurringOpen,
  })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['problems'] })
    qc.invalidateQueries({ queryKey: ['recurring'] })
  }

  const save = useMutation({
    mutationFn: async () => {
      const body: any = {
        title: form.title.trim(), description: form.description, priority: form.priority,
        category: form.category ? Number(form.category) : null,
        root_cause: form.root_cause, workaround: form.workaround, permanent_fix: form.permanent_fix,
      }
      if (form.owner_id) body.owner_id = Number(form.owner_id)
      if (editing) return api(`/problems/${editing.id}/`, { method: 'PATCH', body })
      return api('/problems/', { method: 'POST', body })
    },
    onSuccess: (created: any) => {
      toast.success(editing ? 'Problème mis à jour.' : 'Problème créé.')
      setModalOpen(false)
      setEditing(null)
      invalidate()
      if (detail) {
        api(`/problems/${created.id}/`).then(setDetail).catch(() => {})
      }
    },
    onError: (e: any) => toast.error(e),
  })

  const saveDetail = useMutation({
    mutationFn: () => api(`/problems/${detail.id}/`, {
      method: 'PATCH',
      body: { root_cause: detailForm.root_cause, workaround: detailForm.workaround, permanent_fix: detailForm.permanent_fix, status: detailForm.status },
    }),
    onSuccess: (p: any) => {
      toast.success('Analyse enregistrée.')
      setDetail(p)
      setDetailForm({ root_cause: p.root_cause, workaround: p.workaround, permanent_fix: p.permanent_fix, status: p.status })
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const linkTicket = useMutation({
    mutationFn: (ticketId: number) => api(`/problems/${detail.id}/incidents/`, { method: 'POST', body: { ticket_ids: [ticketId] } }),
    onSuccess: (p: any) => {
      toast.success('Incident associé au problème.')
      setDetail(p)
      setTicketSearch('')
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const unlinkTicket = useMutation({
    mutationFn: (ticketId: number) => api(`/problems/${detail.id}/incidents/${ticketId}/unlink/`, { method: 'POST' }),
    onSuccess: (p: any) => {
      toast.success('Incident dissocié.')
      setDetail(p)
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const publish = useMutation({
    mutationFn: () => api<any>(`/problems/${detail.id}/publish/`, { method: 'POST', body: { is_public: true } }),
    onSuccess: (res) => {
      toast.success('Erreur connue publiée dans la base de connaissances.')
      setDetail(res.problem)
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const openDetail = (p: any) => {
    setDetail(p)
    setDetailForm({ root_cause: p.root_cause || '', workaround: p.workaround || '', permanent_fix: p.permanent_fix || '', status: p.status })
    setTicketSearch('')
  }

  const openCreate = () => {
    setEditing(null)
    setForm({ title: '', description: '', priority: 'normal', category: '', owner_id: '', root_cause: '', workaround: '', permanent_fix: '' })
    setModalOpen(true)
  }

  const createFromCluster = async (cluster: any) => {
    try {
      const created = await api<any>('/problems/', {
        method: 'POST',
        body: {
          title: cluster.title,
          description: `Problème créé depuis la détection de récurrence (${cluster.size} incidents similaires, similarité moyenne ${Math.round(cluster.similarity * 100)}%).\n\nIncidents : ${cluster.tickets.map((t: any) => t.number).join(', ')}`,
          priority: cluster.suggested_priority,
        },
      })
      await api(`/problems/${created.id}/incidents/`, { method: 'POST', body: { ticket_ids: cluster.ticket_ids } })
      toast.success(`Problème ${created.number} créé avec ${cluster.size} incidents associés.`)
      setRecurringOpen(false)
      invalidate()
      const fresh = await api<any>(`/problems/${created.id}/`)
      openDetail(fresh)
    } catch (e) {
      toast.error(e)
    }
  }

  const problems = data?.results || []

  return (
    <div>
      <PageHeader
        title="Gestion des problèmes"
        subtitle="Analyse des causes racines, solutions temporaires et documentation des erreurs connues."
        actions={
          <>
            {canManage && (
              <button className="btn-secondary btn-sm" onClick={() => setRecurringOpen(true)}><Repeat className="h-3.5 w-3.5" /> Détecter les récurrences</button>
            )}
            {canManage && <button className="btn-primary btn-sm" onClick={openCreate}><Plus className="h-3.5 w-3.5" /> Nouveau problème</button>}
          </>
        }
      />

      <div className="mb-4 flex flex-wrap gap-2.5">
        <div className="relative min-w-[220px] flex-1 sm:max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
          <input className="input h-9 pl-9" placeholder="Rechercher un problème…" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <select className="input h-9 w-44" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">Tous les statuts</option>
          {Object.entries(PROBLEM_STATUS_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger les problèmes." onRetry={() => refetch()} />}

      {data && (
        <div className="grid gap-3">
          {problems.length === 0 && <div className="card p-8 text-center text-sm text-zinc-500">Aucun problème enregistré.</div>}
          {problems.map((p: any) => (
            <button key={p.id} onClick={() => openDetail(p)} className="card flex flex-wrap items-center gap-3 p-4 text-left transition hover:border-brand-300 dark:hover:border-brand-700">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-violet-50 text-violet-600 dark:bg-violet-950 dark:text-violet-300"><CircleDot className="h-5 w-5" /></span>
              <div className="min-w-[200px] flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-medium text-zinc-500">{p.number}</span>
                  <StatusBadge status={p.status} label={PROBLEM_STATUS_LABELS[p.status]} />
                  <PriorityBadge priority={p.priority} />
                  {p.is_published && <Badge tone="green"><BookOpen className="h-3 w-3" /> Erreur connue publiée</Badge>}
                </div>
                <p className="mt-1 font-medium text-zinc-900 dark:text-zinc-100">{p.title}</p>
                <p className="mt-0.5 text-xs text-zinc-500">{p.category_name || 'Sans catégorie'} · Responsable : {p.owner?.name || '—'} · {p.incident_count} incident(s) associé(s) · créé le {fmtDate(p.created_at, false)}</p>
              </div>
            </button>
          ))}
        </div>
      )}

      {/* Modal création / édition */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Modifier ${editing.number}` : 'Nouveau problème'}
        size="lg"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setModalOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={form.title.trim().length < 3 || save.isPending} onClick={() => save.mutate()}>Enregistrer</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Titre" required><input className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Ex. : Instabilité du service VPN" /></Field>
          <Field label="Description"><textarea className="input min-h-[80px]" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Priorité">
              <select className="input" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                {Object.entries(PRIORITY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
            <Field label="Catégorie">
              <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option value="">—</option>
                {(categories.data || []).map((c: any) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
              </select>
            </Field>
            <Field label="Responsable">
              <select className="input" value={form.owner_id} onChange={(e) => setForm({ ...form, owner_id: e.target.value })}>
                <option value="">Moi-même</option>
                {(agents.data || []).map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Cause racine"><textarea className="input min-h-[70px] text-xs" value={form.root_cause} onChange={(e) => setForm({ ...form, root_cause: e.target.value })} /></Field>
            <Field label="Solution temporaire (workaround)"><textarea className="input min-h-[70px] text-xs" value={form.workaround} onChange={(e) => setForm({ ...form, workaround: e.target.value })} /></Field>
            <Field label="Solution définitive"><textarea className="input min-h-[70px] text-xs" value={form.permanent_fix} onChange={(e) => setForm({ ...form, permanent_fix: e.target.value })} /></Field>
          </div>
        </div>
      </Modal>

      {/* Modal détail */}
      <Modal
        open={!!detail}
        onClose={() => setDetail(null)}
        title={detail ? `Problème ${detail.number}` : ''}
        size="xl"
        footer={
          canManage && detail ? (
            <>
              <button className="btn-secondary" onClick={() => { setEditing(detail); setForm({ title: detail.title, description: detail.description, priority: detail.priority, category: detail.category || '', owner_id: detail.owner?.id || '', root_cause: detail.root_cause, workaround: detail.workaround, permanent_fix: detail.permanent_fix }); setDetail(null); setModalOpen(true) }}>Modifier les informations</button>
              <button className="btn-primary" disabled={saveDetail.isPending} onClick={() => saveDetail.mutate()}>Enregistrer l'analyse</button>
            </>
          ) : <button className="btn-secondary" onClick={() => setDetail(null)}>Fermer</button>
        }
      >
        {detail && (
          <div className="space-y-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={detail.status} label={PROBLEM_STATUS_LABELS[detail.status]} />
                <PriorityBadge priority={detail.priority} />
                {detail.is_published && <Badge tone="green">Publié en KB</Badge>}
              </div>
              <h3 className="mt-2 text-lg font-semibold">{detail.title}</h3>
              <p className="mt-1 whitespace-pre-line text-sm text-zinc-600 dark:text-zinc-300">{detail.description || 'Pas de description.'}</p>
              <p className="mt-1 text-xs text-zinc-500">{detail.category_name || 'Sans catégorie'} · Responsable : {detail.owner?.name || '—'}</p>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <Field label="Cause racine (root cause)">
                <textarea className="input min-h-[90px] text-xs" disabled={!canManage} value={detailForm.root_cause || ''} onChange={(e) => setDetailForm({ ...detailForm, root_cause: e.target.value })} placeholder="Analyse de la cause racine…" />
              </Field>
              <Field label="Solution temporaire">
                <textarea className="input min-h-[90px] text-xs" disabled={!canManage} value={detailForm.workaround || ''} onChange={(e) => setDetailForm({ ...detailForm, workaround: e.target.value })} placeholder="Contournement documenté…" />
              </Field>
              <Field label="Solution définitive">
                <textarea className="input min-h-[90px] text-xs" disabled={!canManage} value={detailForm.permanent_fix || ''} onChange={(e) => setDetailForm({ ...detailForm, permanent_fix: e.target.value })} placeholder="Correctif pérenne…" />
              </Field>
            </div>
            {canManage && (
              <div className="flex flex-wrap items-end gap-3">
                <Field label="Statut">
                  <select className="input h-9 w-48" value={detailForm.status || 'identified'} onChange={(e) => setDetailForm({ ...detailForm, status: e.target.value })}>
                    {Object.entries(PROBLEM_STATUS_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                </Field>
                <button className="btn-secondary btn-sm mb-0.5" disabled={publish.isPending} onClick={() => publish.mutate()}>
                  <BookOpen className="h-3.5 w-3.5" /> Publier l'erreur connue en KB
                </button>
              </div>
            )}

            <div className="border-t pt-3">
              <p className="mb-2 text-sm font-semibold">Incidents associés ({detail.incidents?.length || 0})</p>
              <div className="space-y-1.5">
                {(detail.incidents || []).map((t: any) => (
                  <div key={t.id} className="flex items-center gap-2 rounded-lg border px-3 py-2 text-sm">
                    <Link to={`/tickets/${t.id}`} className="font-mono text-xs text-zinc-500 hover:text-brand-600">{t.number}</Link>
                    <Link to={`/tickets/${t.id}`} className="flex-1 truncate hover:text-brand-600">{t.title}</Link>
                    <StatusBadge status={t.status} />
                    {canManage && <button className="text-zinc-400 hover:text-red-600" onClick={() => unlinkTicket.mutate(t.id)} title="Dissocier"><Unlink className="h-3.5 w-3.5" /></button>}
                  </div>
                ))}
                {(detail.incidents || []).length === 0 && <p className="text-xs text-zinc-500">Aucun incident associé.</p>}
              </div>
              {canManage && (
                <div className="mt-3">
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
                    <input className="input h-9 pl-9" placeholder="Rechercher un incident à associer…" value={ticketSearch} onChange={(e) => setTicketSearch(e.target.value)} />
                  </div>
                  {(ticketLookup.data?.results || []).length > 0 && (
                    <div className="mt-1.5 space-y-1">
                      {ticketLookup.data.results.map((t: any) => (
                        <button key={t.id} onClick={() => linkTicket.mutate(t.id)} className="flex w-full items-center gap-2 rounded-lg border px-3 py-1.5 text-left text-xs transition hover:border-brand-300 hover:bg-brand-50/50 dark:hover:bg-brand-950/30">
                          <Link2 className="h-3.5 w-3.5 text-zinc-400" />
                          <span className="font-mono text-zinc-500">{t.number}</span>
                          <span className="flex-1 truncate">{t.title}</span>
                          <StatusBadge status={t.status} />
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Modal récurrences */}
      <Modal
        open={recurringOpen}
        onClose={() => setRecurringOpen(false)}
        title="Détection des incidents récurrents"
        size="lg"
        footer={<button className="btn-secondary" onClick={() => setRecurringOpen(false)}>Fermer</button>}
      >
        <p className="mb-3 text-xs text-zinc-500">
          Analyse automatique des incidents des 90 derniers jours : les groupes de tickets similaires (≥ 3) sont des candidats pour un problème.
        </p>
        {recurring.isLoading && <LoadingBlock label="Analyse des tickets…" />}
        {recurring.data && recurring.data.clusters.length === 0 && (
          <p className="rounded-lg border border-dashed py-8 text-center text-sm text-zinc-500">Aucune récurrence détectée pour le moment.</p>
        )}
        <div className="space-y-3">
          {(recurring.data?.clusters || []).map((c: any, i: number) => (
            <div key={i} className="rounded-xl border p-3.5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-medium">{c.title}</p>
                  <p className="text-xs text-zinc-500">{c.category || 'Sans catégorie'} · {c.size} incidents · similarité moyenne {Math.round(c.similarity * 100)}% · priorité suggérée : {PRIORITY_LABELS[c.suggested_priority]}</p>
                </div>
                {canManage && (
                  <button className="btn-primary btn-sm" onClick={() => createFromCluster(c)}><Sparkles className="h-3.5 w-3.5" /> Créer un problème</button>
                )}
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {c.tickets.map((t: any) => (
                  <Link key={t.id} to={`/tickets/${t.id}`} target="_blank" className="rounded-md border px-2 py-1 text-[11px] hover:border-brand-300">
                    <span className="font-mono text-zinc-500">{t.number}</span> {t.title.slice(0, 40)}
                  </Link>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Modal>
    </div>
  )
}
