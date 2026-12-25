import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { CalendarClock, Check, ChevronRight, GitPullRequest, Plus, RotateCcw, Users, X } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useAgents, useCategories, useUsersList } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Badge, ErrorState, Field, LoadingBlock, Modal, PageHeader, StatusBadge, Tabs } from '../components/ui'
import { CHANGE_STATUS_LABELS, fmtDate } from '../lib/utils'

const TYPE_LABELS: Record<string, string> = { standard: 'Standard', normal: 'Normal', urgent: 'Urgent' }
const RISK_LABELS: Record<string, string> = { low: 'Faible', medium: 'Moyen', high: 'Élevé', critical: 'Critique' }
const RISK_TONES: Record<string, any> = { low: 'green', medium: 'amber', high: 'orange', critical: 'red' }

const emptyForm = {
  title: '', description: '', change_type: 'normal', risk_level: 'low', risk_analysis: '',
  impact_description: '', implementation_plan: '', rollback_plan: '', planned_start: '', planned_end: '',
  category: '', implementer_id: '',
}

export default function Changes() {
  const { user, hasPerm } = useAuth()
  const canManage = hasPerm('change.manage')
  const toast = useToast()
  const qc = useQueryClient()
  const categories = useCategories()
  const agents = useAgents()
  const users = useUsersList()

  const [tab, setTab] = useState('changes')
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<any>(null)
  const [detail, setDetail] = useState<any>(null)
  const [form, setForm] = useState<any>(emptyForm)
  const [submitOpen, setSubmitOpen] = useState(false)
  const [approverIds, setApproverIds] = useState<number[]>([])
  const [decisionComment, setDecisionComment] = useState('')
  const [scheduleStart, setScheduleStart] = useState('')
  const [scheduleEnd, setScheduleEnd] = useState('')
  const [completionNotes, setCompletionNotes] = useState('')
  const [cabOpen, setCabOpen] = useState(false)
  const [cabForm, setCabForm] = useState({ title: '', date: '', notes: '' })

  const changes = useQuery({ queryKey: ['changes'], queryFn: () => api<any>('/changes/', { params: { page_size: 100 } }) })
  const cabs = useQuery({ queryKey: ['cab-meetings'], queryFn: () => api<any>('/cab-meetings/', { params: { page_size: 50 } }) })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['changes'] })
    qc.invalidateQueries({ queryKey: ['cab-meetings'] })
  }

  const refreshDetail = async (id: number) => {
    try {
      const fresh = await api<any>(`/changes/${id}/`)
      setDetail(fresh)
    } catch { /* ignore */ }
  }

  const runAction = useMutation({
    mutationFn: async ({ fn, ok, id }: { fn: () => Promise<any>; ok: string; id?: number }) => {
      await fn()
      return { ok, id }
    },
    onSuccess: (r) => {
      toast.success(r.ok)
      invalidate()
      if (r.id) refreshDetail(r.id)
    },
    onError: (e: any) => toast.error(e),
  })

  const save = useMutation({
    mutationFn: () => {
      const body: any = { ...form }
      if (body.category) body.category = Number(body.category)
      if (body.implementer_id) body.implementer_id = Number(body.implementer_id)
      if (!body.planned_start) body.planned_start = null
      if (!body.planned_end) body.planned_end = null
      return editing ? api(`/changes/${editing.id}/`, { method: 'PATCH', body }) : api('/changes/', { method: 'POST', body })
    },
    onSuccess: (res: any) => {
      toast.success(editing ? 'Changement mis à jour.' : `Changement ${res.number} créé.`)
      setModalOpen(false)
      setEditing(null)
      invalidate()
      if (res?.id) refreshDetail(res.id)
    },
    onError: (e: any) => toast.error(e),
  })

  const createCab = useMutation({
    mutationFn: () => api('/cab-meetings/', { method: 'POST', body: { title: cabForm.title, date: new Date(cabForm.date).toISOString(), notes: cabForm.notes } }),
    onSuccess: () => {
      toast.success('Réunion CAB planifiée.')
      setCabOpen(false)
      setCabForm({ title: '', date: '', notes: '' })
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const openCreate = () => {
    setEditing(null)
    setForm(emptyForm)
    setModalOpen(true)
  }

  const openEdit = (c: any) => {
    setEditing(c)
    setForm({
      title: c.title, description: c.description, change_type: c.change_type, risk_level: c.risk_level,
      risk_analysis: c.risk_analysis || '', impact_description: c.impact_description || '',
      implementation_plan: c.implementation_plan || '', rollback_plan: c.rollback_plan || '',
      planned_start: c.planned_start ? c.planned_start.slice(0, 16) : '', planned_end: c.planned_end ? c.planned_end.slice(0, 16) : '',
      category: c.category || '', implementer_id: c.implementer?.id || '',
    })
    setModalOpen(true)
    setDetail(null)
  }

  const openDetail = (c: any) => {
    setDetail(c)
    setDecisionComment('')
    setCompletionNotes('')
    setScheduleStart(c.planned_start ? c.planned_start.slice(0, 16) : '')
    setScheduleEnd(c.planned_end ? c.planned_end.slice(0, 16) : '')
    setApproverIds((users.data || []).filter((u: any) => ['support_manager', 'itsm_admin', 'agent_l3'].includes(u.role)).map((u: any) => u.id))
  }

  const openSubmit = () => {
    setApproverIds((users.data || []).filter((u: any) => ['support_manager', 'itsm_admin'].includes(u.role)).map((u: any) => u.id))
    setSubmitOpen(true)
  }

  const list = changes.data?.results || []
  const locked = detail && ['completed', 'failed', 'cancelled', 'rejected'].includes(detail.status)
  const myPendingApproval = detail?.approvals?.find((a: any) => a.approver?.id === user?.id && a.decision === 'pending')
  const canDecide = detail?.status === 'pending_approval' && (myPendingApproval || hasPerm('change.approve'))

  return (
    <div>
      <PageHeader
        title="Gestion des changements"
        subtitle="Change Enablement ITIL 4 : standard, normal, urgent, analyse des risques, approbations CAB et rollback."
        actions={
          <>
            {canManage && tab === 'changes' && <button className="btn-primary btn-sm" onClick={openCreate}><Plus className="h-3.5 w-3.5" /> Nouveau changement</button>}
            {hasPerm('cab.manage') && tab === 'cab' && <button className="btn-primary btn-sm" onClick={() => setCabOpen(true)}><Plus className="h-3.5 w-3.5" /> Planifier un CAB</button>}
          </>
        }
      />
      <Tabs tabs={[{ key: 'changes', label: 'Demandes de changement' }, { key: 'cab', label: 'Comités CAB' }]} value={tab} onChange={setTab} />

      {tab === 'changes' && (
        <>
          {changes.isLoading && <LoadingBlock />}
          {changes.isError && <ErrorState message="Impossible de charger les changements." onRetry={() => changes.refetch()} />}
          {changes.data && (
            <div className="card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="table-base">
                  <thead><tr><th>N°</th><th>Titre</th><th>Type</th><th>Risque</th><th>Statut</th><th>Approbations</th><th>Planifié</th><th>Implémenteur</th></tr></thead>
                  <tbody>
                    {list.map((c: any) => (
                      <tr key={c.id} className="cursor-pointer" onClick={() => openDetail(c)}>
                        <td className="font-mono text-xs font-medium text-zinc-500">{c.number}</td>
                        <td className="max-w-[320px]"><p className="line-clamp-1 font-medium">{c.title}</p><p className="line-clamp-1 text-xs text-zinc-500">{c.category_name || 'Sans catégorie'}</p></td>
                        <td><Badge tone={c.change_type === 'urgent' ? 'red' : c.change_type === 'standard' ? 'green' : 'blue'}>{TYPE_LABELS[c.change_type]}</Badge></td>
                        <td><Badge tone={RISK_TONES[c.risk_level]}>{RISK_LABELS[c.risk_level]}</Badge></td>
                        <td><StatusBadge status={c.status} label={CHANGE_STATUS_LABELS[c.status]} /></td>
                        <td className="whitespace-nowrap text-xs">
                          {c.approvals_summary.total === 0 ? <span className="text-zinc-400">—</span> : (
                            <span className="flex items-center gap-1">
                              <span className="text-emerald-600">{c.approvals_summary.approved} ✓</span>
                              {c.approvals_summary.pending > 0 && <span className="text-amber-600">{c.approvals_summary.pending} ⏳</span>}
                              {c.approvals_summary.rejected > 0 && <span className="text-red-600">{c.approvals_summary.rejected} ✗</span>}
                            </span>
                          )}
                        </td>
                        <td className="whitespace-nowrap text-xs text-zinc-500">{c.planned_start ? fmtDate(c.planned_start) : '—'}</td>
                        <td className="text-xs">{c.implementer?.name || '—'}</td>
                      </tr>
                    ))}
                    {list.length === 0 && <tr><td colSpan={8} className="py-10 text-center text-zinc-500">Aucun changement.</td></tr>}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}

      {tab === 'cab' && (
        <div className="grid gap-4 md:grid-cols-2">
          {cabs.isLoading && <LoadingBlock />}
          {(cabs.data?.results || []).map((m: any) => (
            <div key={m.id} className="card p-5">
              <div className="flex items-start gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600 dark:bg-brand-950 dark:text-brand-300"><Users className="h-5 w-5" /></span>
                <div className="flex-1">
                  <h3 className="font-semibold">{m.title}</h3>
                  <p className="flex items-center gap-1 text-xs text-zinc-500"><CalendarClock className="h-3.5 w-3.5" /> {fmtDate(m.date)}</p>
                  {m.notes && <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-300">{m.notes}</p>}
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {(m.changes || []).map((c: any) => (
                      <span key={c.id} className="rounded-md border px-2 py-1 text-[11px]"><span className="font-mono text-zinc-500">{c.number}</span> {c.title.slice(0, 32)}</span>
                    ))}
                    {(m.changes || []).length === 0 && <span className="text-xs text-zinc-400">Aucun changement rattaché à ce comité.</span>}
                  </div>
                </div>
              </div>
            </div>
          ))}
          {(cabs.data?.results || []).length === 0 && !cabs.isLoading && <div className="card p-8 text-center text-sm text-zinc-500 md:col-span-2">Aucune réunion CAB planifiée.</div>}
        </div>
      )}

      {/* Modal création / édition */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Modifier ${editing.number}` : 'Nouvelle demande de changement'}
        size="lg"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setModalOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={form.title.trim().length < 3 || form.description.trim().length < 3 || save.isPending} onClick={() => save.mutate()}>Enregistrer</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Titre" required><input className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Ex. : Mise à jour du firmware du routeur VPN" /></Field>
          <Field label="Description" required><textarea className="input min-h-[70px]" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Type de changement">
              <select className="input" value={form.change_type} onChange={(e) => setForm({ ...form, change_type: e.target.value })}>
                {Object.entries(TYPE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
            <Field label="Niveau de risque">
              <select className="input" value={form.risk_level} onChange={(e) => setForm({ ...form, risk_level: e.target.value })}>
                {Object.entries(RISK_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
            <Field label="Implémenteur">
              <select className="input" value={form.implementer_id} onChange={(e) => setForm({ ...form, implementer_id: e.target.value })}>
                <option value="">—</option>
                {(agents.data || []).map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}
              </select>
            </Field>
          </div>
          <Field label="Catégorie">
            <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="">—</option>
              {(categories.data || []).map((c: any) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
            </select>
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Analyse des risques"><textarea className="input min-h-[70px] text-xs" value={form.risk_analysis} onChange={(e) => setForm({ ...form, risk_analysis: e.target.value })} placeholder="Risques identifiés et mesures de mitigation…" /></Field>
            <Field label="Impact"><textarea className="input min-h-[70px] text-xs" value={form.impact_description} onChange={(e) => setForm({ ...form, impact_description: e.target.value })} placeholder="Services et utilisateurs impactés…" /></Field>
            <Field label="Plan d'implémentation"><textarea className="input min-h-[70px] text-xs" value={form.implementation_plan} onChange={(e) => setForm({ ...form, implementation_plan: e.target.value })} placeholder="Étapes détaillées de mise en œuvre…" /></Field>
            <Field label="Plan de retour arrière (rollback)" required><textarea className="input min-h-[70px] text-xs" value={form.rollback_plan} onChange={(e) => setForm({ ...form, rollback_plan: e.target.value })} placeholder="Procédure de retour à l'état précédent…" /></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Début planifié"><input type="datetime-local" className="input" value={form.planned_start} onChange={(e) => setForm({ ...form, planned_start: e.target.value })} /></Field>
            <Field label="Fin planifiée"><input type="datetime-local" className="input" value={form.planned_end} onChange={(e) => setForm({ ...form, planned_end: e.target.value })} /></Field>
          </div>
          <p className="text-xs text-zinc-500">Pour être soumis, le changement doit avoir une description, un impact et un plan de rollback. Les changements « Standard » sont approuvés automatiquement.</p>
        </div>
      </Modal>

      {/* Modal détail */}
      <Modal
        open={!!detail}
        onClose={() => setDetail(null)}
        title={detail ? `Changement ${detail.number}` : ''}
        size="xl"
        footer={
          detail && canManage && !locked ? (
            <>
              <button className="btn-secondary" onClick={() => openEdit(detail)}>Modifier</button>
              {['draft', 'assessment'].includes(detail.status) && <button className="btn-primary" onClick={openSubmit}>Soumettre pour approbation</button>}
              {detail.status === 'approved' && (
                <button className="btn-primary" onClick={() => runAction.mutate({ id: detail.id, ok: 'Changement planifié.', fn: () => api(`/changes/${detail.id}/schedule/`, { method: 'POST', body: { planned_start: scheduleStart ? new Date(scheduleStart).toISOString() : detail.planned_start, planned_end: scheduleEnd ? new Date(scheduleEnd).toISOString() : detail.planned_end } }) })}>
                  Planifier
                </button>
              )}
              {['approved', 'scheduled'].includes(detail.status) && <button className="btn-primary" onClick={() => runAction.mutate({ id: detail.id, ok: 'Exécution démarrée.', fn: () => api(`/changes/${detail.id}/start/`, { method: 'POST' }) })}>Démarrer l'exécution</button>}
              {detail.status === 'in_progress' && (
                <>
                  <button className="btn-primary" onClick={() => runAction.mutate({ id: detail.id, ok: 'Changement terminé.', fn: () => api(`/changes/${detail.id}/complete/`, { method: 'POST', body: { completion_notes: completionNotes } }) })}>Marquer terminé</button>
                  <button className="btn-danger" onClick={() => runAction.mutate({ id: detail.id, ok: 'Changement marqué échoué.', fn: () => api(`/changes/${detail.id}/fail/`, { method: 'POST' }) })}>Signaler un échec</button>
                </>
              )}
              {!['in_progress', 'completed', 'failed', 'cancelled', 'rejected'].includes(detail.status) && (
                <button className="btn-ghost" onClick={() => runAction.mutate({ id: detail.id, ok: 'Changement annulé.', fn: () => api(`/changes/${detail.id}/cancel/`, { method: 'POST' }) })}><RotateCcw className="h-3.5 w-3.5" /> Annuler</button>
              )}
            </>
          ) : <button className="btn-secondary" onClick={() => setDetail(null)}>Fermer</button>
        }
      >
        {detail && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={detail.status} label={CHANGE_STATUS_LABELS[detail.status]} />
              <Badge tone={detail.change_type === 'urgent' ? 'red' : detail.change_type === 'standard' ? 'green' : 'blue'}>{TYPE_LABELS[detail.change_type]}</Badge>
              <Badge tone={RISK_TONES[detail.risk_level]}>Risque {RISK_LABELS[detail.risk_level]}</Badge>
              {detail.cab_title && <Badge tone="purple">CAB : {detail.cab_title}</Badge>}
            </div>
            <h3 className="text-lg font-semibold">{detail.title}</h3>
            <p className="whitespace-pre-line text-sm text-zinc-600 dark:text-zinc-300">{detail.description}</p>

            <div className="grid gap-3 text-sm sm:grid-cols-3">
              <div className="rounded-lg border p-3"><p className="text-[11px] font-medium uppercase text-zinc-500">Demandeur</p><p className="mt-1">{detail.requester?.name}</p></div>
              <div className="rounded-lg border p-3"><p className="text-[11px] font-medium uppercase text-zinc-500">Implémenteur</p><p className="mt-1">{detail.implementer?.name || '—'}</p></div>
              <div className="rounded-lg border p-3"><p className="text-[11px] font-medium uppercase text-zinc-500">Catégorie</p><p className="mt-1">{detail.category_name || '—'}</p></div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {[
                ['Analyse des risques', detail.risk_analysis],
                ["Impact", detail.impact_description],
                ["Plan d'implémentation", detail.implementation_plan],
                ['Plan de rollback', detail.rollback_plan],
              ].map(([label, value]) => (
                <div key={label as string} className="rounded-lg border p-3">
                  <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-500">{label}</p>
                  <p className="mt-1 whitespace-pre-line text-sm text-zinc-700 dark:text-zinc-300">{(value as string) || <span className="text-zinc-400">Non renseigné</span>}</p>
                </div>
              ))}
            </div>

            <div className="rounded-lg border p-3 text-sm">
              <p className="mb-2 flex items-center gap-1.5 font-medium"><CalendarClock className="h-4 w-4" /> Planification</p>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div><span className="text-zinc-500">Prévu :</span> {detail.planned_start ? fmtDate(detail.planned_start) : '—'} → {detail.planned_end ? fmtDate(detail.planned_end) : '—'}</div>
                <div><span className="text-zinc-500">Réel :</span> {detail.actual_start ? fmtDate(detail.actual_start) : '—'} → {detail.actual_end ? fmtDate(detail.actual_end) : '—'}</div>
              </div>
              {detail.status === 'approved' && canManage && (
                <div className="mt-3 flex flex-wrap items-end gap-2 border-t pt-3">
                  <Field label="Début"><input type="datetime-local" className="input h-9 w-52 text-xs" value={scheduleStart} onChange={(e) => setScheduleStart(e.target.value)} /></Field>
                  <Field label="Fin"><input type="datetime-local" className="input h-9 w-52 text-xs" value={scheduleEnd} onChange={(e) => setScheduleEnd(e.target.value)} /></Field>
                </div>
              )}
              {detail.status === 'in_progress' && canManage && (
                <div className="mt-3 border-t pt-3">
                  <Field label="Compte rendu d'exécution (optionnel)">
                    <textarea className="input min-h-[60px] text-xs" value={completionNotes} onChange={(e) => setCompletionNotes(e.target.value)} placeholder="Résultat, écarts, incidents…" />
                  </Field>
                </div>
              )}
            </div>

            <div className="rounded-lg border p-3">
              <p className="mb-2 flex items-center gap-1.5 text-sm font-medium"><GitPullRequest className="h-4 w-4" /> Approbations ({detail.approvals.length})</p>
              {detail.approvals.length === 0 && <p className="text-xs text-zinc-500">Aucune approbation requise pour l'instant.</p>}
              <div className="space-y-1.5">
                {detail.approvals.map((a: any) => (
                  <div key={a.id} className="flex flex-wrap items-center gap-2 rounded-lg border px-3 py-2 text-sm">
                    <span className="font-medium">{a.approver?.name}</span>
                    <Badge tone={a.decision === 'approved' ? 'green' : a.decision === 'rejected' ? 'red' : 'amber'}>
                      {a.decision === 'approved' ? 'Approuvé' : a.decision === 'rejected' ? 'Rejeté' : 'En attente'}
                    </Badge>
                    {a.comment && <span className="text-xs text-zinc-500">« {a.comment} »</span>}
                    <span className="ml-auto text-[11px] text-zinc-400">{a.decided_at ? fmtDate(a.decided_at) : `demandé le ${fmtDate(a.requested_at)}`}</span>
                  </div>
                ))}
              </div>
              {canDecide && detail.status === 'pending_approval' && (
                <div className="mt-3 border-t pt-3">
                  {!myPendingApproval && <p className="mb-2 text-xs text-amber-600">Vous n'êtes pas désigné comme approbateur de ce changement.</p>}
                  {myPendingApproval && (
                    <>
                      <input className="input mb-2" placeholder="Commentaire de décision (optionnel)" value={decisionComment} onChange={(e) => setDecisionComment(e.target.value)} />
                      <div className="flex gap-2">
                        <button className="btn-primary btn-sm" disabled={runAction.isPending} onClick={() => runAction.mutate({ id: detail.id, ok: 'Changement approuvé.', fn: () => api(`/changes/${detail.id}/decide/`, { method: 'POST', body: { decision: 'approved', comment: decisionComment } }) })}><Check className="h-3.5 w-3.5" /> Approuver</button>
                        <button className="btn-danger btn-sm" disabled={runAction.isPending} onClick={() => runAction.mutate({ id: detail.id, ok: 'Changement rejeté.', fn: () => api(`/changes/${detail.id}/decide/`, { method: 'POST', body: { decision: 'rejected', comment: decisionComment } }) })}><X className="h-3.5 w-3.5" /> Rejeter</button>
                      </div>
                    </>
                  )}
                </div>
              )}
            </div>

            {detail.linked_ticket_numbers?.length > 0 && (
              <p className="text-xs text-zinc-500">Tickets liés : {detail.linked_ticket_numbers.join(', ')}</p>
            )}
          </div>
        )}
      </Modal>

      {/* Modal soumission / approbateurs */}
      <Modal
        open={submitOpen}
        onClose={() => setSubmitOpen(false)}
        title={`Soumettre ${detail?.number || ''} pour approbation`}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setSubmitOpen(false)}>Annuler</button>
            <button
              className="btn-primary"
              disabled={runAction.isPending}
              onClick={() => {
                runAction.mutate({
                  id: detail.id, ok: 'Changement soumis.',
                  fn: () => api(`/changes/${detail.id}/submit/`, { method: 'POST', body: { approver_ids: approverIds } }),
                })
                setSubmitOpen(false)
              }}
            >
              Soumettre
            </button>
          </>
        }
      >
        {detail?.change_type === 'standard' ? (
          <p className="text-sm text-zinc-600 dark:text-zinc-300">Changement <strong>Standard</strong> : il sera approuvé automatiquement (processus pré-autorisé).</p>
        ) : (
          <div>
            <p className="mb-2 text-sm text-zinc-600 dark:text-zinc-300">Sélectionnez les approbateurs ({detail?.change_type === 'urgent' ? 'procédure urgente — un approbateur suffit' : 'comité CAB'}) :</p>
            <div className="max-h-60 space-y-1 overflow-y-auto rounded-lg border p-2">
              {(users.data || []).filter((u: any) => u.is_active && u.role !== 'requester' && u.role !== 'auditor').map((u: any) => (
                <label key={u.id} className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-zinc-50 dark:hover:bg-zinc-800">
                  <input
                    type="checkbox"
                    className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500"
                    checked={approverIds.includes(u.id)}
                    onChange={() => setApproverIds((ids) => ids.includes(u.id) ? ids.filter((x) => x !== u.id) : [...ids, u.id])}
                  />
                  <span className="flex-1">{u.name}</span>
                  <span className="text-xs text-zinc-500">{u.role}</span>
                </label>
              ))}
            </div>
          </div>
        )}
      </Modal>

      <Modal
        open={cabOpen}
        onClose={() => setCabOpen(false)}
        title="Planifier une réunion CAB"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setCabOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={!cabForm.title.trim() || !cabForm.date || createCab.isPending} onClick={() => createCab.mutate()}>Créer</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Titre" required><input className="input" value={cabForm.title} onChange={(e) => setCabForm({ ...cabForm, title: e.target.value })} placeholder="Ex. : CAB hebdomadaire" /></Field>
          <Field label="Date et heure" required><input type="datetime-local" className="input" value={cabForm.date} onChange={(e) => setCabForm({ ...cabForm, date: e.target.value })} /></Field>
          <Field label="Ordre du jour / notes"><textarea className="input min-h-[70px]" value={cabForm.notes} onChange={(e) => setCabForm({ ...cabForm, notes: e.target.value })} /></Field>
        </div>
      </Modal>
    </div>
  )
}
