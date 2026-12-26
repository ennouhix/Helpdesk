import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  AlertTriangle, ArrowLeft, ArrowLeftRight, ArrowRightLeft, Bot, CheckCircle2, Clock, Download, GitMerge, History,
  Lock, MessageSquare, Paperclip, Send, Sparkles, Star, ThumbsUp, UserCheck, XCircle, Timer, Info, LayoutGrid,
} from 'lucide-react'
import { api, downloadFile } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useAgents, useTeams } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Avatar, Badge, ErrorState, Field, LoadingBlock, Modal, PriorityBadge, StatusBadge, TypeBadge } from '../components/ui'
import { APPROVAL_LABELS, APPROVAL_TONES, cn, CRITICALITY_LABELS, fmtDate, fmtDuration, fmtRelative, PRIORITY_LABELS, STATUS_LABELS } from '../lib/utils'

const NEXT_ACTIONS: Record<string, { status: string; label: string; primary?: boolean }[]> = {
  new: [
    { status: 'qualification', label: 'Qualifier' },
    { status: 'in_progress', label: 'Prendre en charge', primary: true },
    { status: 'pending', label: 'Mettre en attente' },
    { status: 'resolved', label: 'Résoudre' },
  ],
  qualification: [
    { status: 'in_progress', label: 'Prendre en charge', primary: true },
    { status: 'pending', label: 'Mettre en attente' },
    { status: 'resolved', label: 'Résoudre' },
  ],
  open: [
    { status: 'qualification', label: 'Qualifier' },
    { status: 'in_progress', label: 'Prendre en charge', primary: true },
    { status: 'pending', label: 'Mettre en attente' },
    { status: 'resolved', label: 'Résoudre' },
  ],
  assigned: [
    { status: 'in_progress', label: 'Démarrer', primary: true },
    { status: 'pending', label: 'Mettre en attente' },
    { status: 'resolved', label: 'Résoudre' },
  ],
  in_progress: [
    { status: 'pending', label: 'Mettre en attente' },
    { status: 'resolved', label: 'Résoudre', primary: true },
    { status: 'closed', label: 'Fermer' },
  ],
  pending: [
    { status: 'in_progress', label: 'Reprendre le traitement', primary: true },
    { status: 'resolved', label: 'Résoudre' },
  ],
  resolved: [
    { status: 'closed', label: 'Fermer', primary: true },
    { status: 'open', label: 'Réouvrir' },
  ],
  closed: [{ status: 'open', label: 'Réouvrir' }],
}

const ACTION_LABELS: Record<string, string> = {
  created: 'Ticket créé', sla_applied: 'SLA appliqué', status_changed: 'Statut modifié', assigned: 'Affectation modifiée',
  team_changed: 'Équipe modifiée', auto_assigned: 'Affectation automatique', commented: 'Commentaire ajouté',
  first_response: 'Première réponse', attachment_added: 'Pièce jointe ajoutée', attachment_removed: 'Pièce jointe supprimée',
  sla_paused: 'SLA suspendu', sla_resumed: 'SLA repris', sla_recalculated: 'SLA recalculé', sla_warning: 'Alerte SLA',
  sla_response_breached: 'SLA prise en charge dépassé', sla_resolution_breached: 'SLA résolution dépassé',
  merged_from: 'Ticket fusionné entrant', merged_into: 'Ticket fusionné vers', related: 'Relation ajoutée',
  related_by: 'Relation entrante', reopened: 'Ticket réouvert', rated: 'Satisfaction évaluée', updated: 'Champ modifié',
  problem_linked: 'Problème associé', problem_unlinked: 'Problème dissocié',
  escalated: 'Ticket escaladé', transferred: 'Ticket transféré', qualified: 'Ticket qualifié',
  approval_requested: 'Approbation demandée', service_approved: 'Demande approuvée', service_rejected: 'Demande refusée',
}

function SlaCell({ label, children, tone = 'default' }: { label: string; children: React.ReactNode; tone?: 'default' | 'danger' | 'success' | 'warning' }) {
  return (
    <div className="min-w-0">
      <p className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-zinc-400 dark:text-zinc-500">{label}</p>
      <div className={cn(
        'mt-1 text-[13px] font-medium',
        tone === 'danger' && 'text-red-600 dark:text-red-400',
        tone === 'success' && 'text-emerald-700 dark:text-emerald-400',
        tone === 'warning' && 'text-amber-700 dark:text-amber-400',
      )}>
        {children}
      </div>
    </div>
  )
}

export default function TicketDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()
  const { user, hasPerm } = useAuth()
  const agents = useAgents()
  const teams = useTeams()

  const canViewAll = hasPerm('ticket.view_all')
  const canAssign = hasPerm('ticket.assign')
  const canTransitionAll = hasPerm('ticket.transition')
  const canTransition = canTransitionAll || hasPerm('ticket.reopen')
  const canComment = hasPerm('ticket.comment')
  const canMerge = hasPerm('ticket.merge')
  const canAttach = hasPerm('ticket.attach')
  const canApprove = hasPerm('service.approve')

  const [comment, setComment] = useState('')
  const [internal, setInternal] = useState(false)
  const [commentFiles, setCommentFiles] = useState<File[]>([])
  const [assignOpen, setAssignOpen] = useState(false)
  const [assignAgent, setAssignAgent] = useState('')
  const [escalateOpen, setEscalateOpen] = useState(false)
  const [escalateReason, setEscalateReason] = useState('')
  const [transferOpen, setTransferOpen] = useState(false)
  const [transferAgent, setTransferAgent] = useState('')
  const [transferNote, setTransferNote] = useState('')
  const [approveOpen, setApproveOpen] = useState(false)
  const [rejectOpen, setRejectOpen] = useState(false)
  const [approvalNote, setApprovalNote] = useState('')
  const [assignTeam, setAssignTeam] = useState('')
  const [mergeOpen, setMergeOpen] = useState(false)
  const [mergeSearch, setMergeSearch] = useState('')
  const [mergeTarget, setMergeTarget] = useState<any>(null)
  const [relOpen, setRelOpen] = useState(false)
  const [relSearch, setRelSearch] = useState('')
  const [relType, setRelType] = useState('related')
  const [relTarget, setRelTarget] = useState<any>(null)
  const [csatComment, setCsatComment] = useState('')
  const [showHistory, setShowHistory] = useState(false)

  const { data: ticket, isLoading, isError, refetch } = useQuery({
    queryKey: ['ticket', id],
    queryFn: () => api<any>(`/tickets/${id}/`),
  })

  const { data: insights } = useQuery({
    queryKey: ['ticket-ai', id],
    queryFn: () => api<any>(`/tickets/${id}/ai-insights/`),
    enabled: !!ticket,
    staleTime: 60000,
  })

  const searchTickets = useQuery({
    queryKey: ['ticket-search', mergeSearch],
    queryFn: () => api<any>('/tickets/', { params: { search: mergeSearch, page_size: 8, exclude_merged: 1 } }),
    enabled: mergeSearch.trim().length > 1,
  })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['ticket', id] })
    qc.invalidateQueries({ queryKey: ['ticket-ai', id] })
    qc.invalidateQueries({ queryKey: ['tickets'] })
    qc.invalidateQueries({ queryKey: ['my-tickets'] })
    qc.invalidateQueries({ queryKey: ['kanban'] })
  }

  const action = useMutation({
    mutationFn: async ({ fn, ok }: { fn: () => Promise<any>; ok: string }) => {
      const res = await fn()
      return { res, ok }
    },
    onSuccess: (d) => {
      toast.success(d.ok)
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const submitComment = (e: React.FormEvent) => {
    e.preventDefault()
    if (!comment.trim() && commentFiles.length === 0) return
    const fd = new FormData()
    fd.append('body', comment.trim() || '(pièce jointe)')
    fd.append('is_internal', internal ? 'true' : 'false')
    commentFiles.forEach((f) => fd.append('files', f))
    action.mutate({
      fn: () => api(`/tickets/${id}/comments/`, { method: 'POST', form: fd }),
      ok: internal ? 'Note interne ajoutée.' : 'Commentaire publié.',
    })
    setComment('')
    setCommentFiles([])
    setInternal(false)
  }

  const doTransition = (status: string) => {
    if (status === 'open' && !canViewAll) {
      action.mutate({ fn: () => api(`/tickets/${id}/reopen/`, { method: 'POST' }), ok: 'Ticket réouvert.' })
      return
    }
    action.mutate({ fn: () => api(`/tickets/${id}/transition/`, { method: 'POST', body: { status } }), ok: `Statut mis à jour : ${STATUS_LABELS[status]}.` })
  }

  const takeOwn = () => {
    if (!ticket) return
    if (ticket.status === 'new' || ticket.status === 'open') {
      action.mutate({
        fn: async () => {
          await api(`/tickets/${id}/assign/`, { method: 'POST', body: { assignee_id: user?.id } })
          const fresh = await api<any>(`/tickets/${id}/`)
          if (fresh.status === 'new' || fresh.status === 'open') {
            return api(`/tickets/${id}/transition/`, { method: 'POST', body: { status: 'in_progress' } })
          }
          return fresh
        },
        ok: 'Ticket pris en charge.',
      })
    } else {
      doTransition('in_progress')
    }
  }

  const openAssign = () => {
    setAssignAgent(ticket?.assignee?.id ? String(ticket.assignee.id) : '')
    setAssignTeam(ticket?.team ? String(ticket.team) : '')
    setAssignOpen(true)
  }

  const submitAssign = () => {
    const body: any = {}
    if (assignTeam) body.team_id = Number(assignTeam)
    if (assignAgent) body.assignee_id = Number(assignAgent)
    action.mutate({ fn: () => api(`/tickets/${id}/assign/`, { method: 'POST', body }), ok: 'Affectation mise à jour.' })
    setAssignOpen(false)
  }

  const submitApproval = (decision: 'approve' | 'reject') => {
    if (decision === 'reject' && !approvalNote.trim()) {
      toast.toast('Indiquez le motif du refus.', 'error')
      return
    }
    action.mutate({
      fn: () => api(`/tickets/${id}/${decision}/`, { method: 'POST', body: { note: approvalNote.trim() } }),
      ok: decision === 'approve' ? 'Demande approuvée.' : 'Demande refusée.',
    })
    setApproveOpen(false)
    setRejectOpen(false)
    setApprovalNote('')
  }

  const submitEscalate = () => {
    action.mutate({
      fn: () => api(`/tickets/${id}/escalate/`, { method: 'POST', body: { reason: escalateReason.trim() } }),
      ok: 'Ticket escaladé en incident majeur.',
    })
    setEscalateOpen(false)
    setEscalateReason('')
  }

  const openTransfer = () => {
    setTransferAgent(ticket?.assignee?.id ? String(ticket.assignee.id) : '')
    setTransferNote('')
    setTransferOpen(true)
  }

  const submitTransfer = () => {
    if (!transferAgent) return
    action.mutate({
      fn: () => api(`/tickets/${id}/transfer/`, { method: 'POST', body: { assignee_id: Number(transferAgent), note: transferNote.trim() } }),
      ok: 'Ticket transféré.',
    })
    setTransferOpen(false)
  }

  const uploadAttachments = async (files: FileList | null) => {
    if (!files || files.length === 0) return
    const fd = new FormData()
    Array.from(files).forEach((f) => fd.append('files', f))
    action.mutate({ fn: () => api(`/tickets/${id}/attachments/`, { method: 'POST', form: fd }), ok: 'Pièce(s) jointe(s) ajoutée(s).' })
  }

  const submitMerge = () => {
    if (!mergeTarget) return
    action.mutate({
      fn: () => api(`/tickets/${id}/merge/`, { method: 'POST', body: { target_id: mergeTarget.id } }).then(() => mergeTarget),
      ok: `Ticket fusionné dans ${mergeTarget.number}.`,
    })
    setMergeOpen(false)
  }

  const submitRelation = async () => {
    if (!relTarget) return
    action.mutate({
      fn: () => api(`/tickets/${id}/relations/`, { method: 'POST', body: { to_ticket_id: relTarget.id, relation_type: relType } }),
      ok: 'Relation ajoutée.',
    })
    setRelOpen(false)
    setRelTarget(null)
    setRelSearch('')
  }

  const rate = (score: number) => {
    action.mutate({ fn: () => api(`/tickets/${id}/rate/`, { method: 'POST', body: { score, comment: csatComment } }), ok: 'Merci pour votre évaluation !' })
    setCsatComment('')
  }

  const applySuggestion = (field: 'category' | 'priority', value: any) => {
    action.mutate({ fn: () => api(`/tickets/${id}/`, { method: 'PATCH', body: { [field]: value } }), ok: 'Suggestion appliquée au ticket.' })
  }

  const sla = ticket?.sla
  const nextActions = useMemo(() => {
    if (!ticket || !canTransition) return []
    const list = NEXT_ACTIONS[ticket.status] || []
    if (!canTransitionAll) {
      if (ticket.status === 'resolved' || ticket.status === 'closed') return list.filter((a) => a.status === 'open')
      return []
    }
    if (canViewAll && ['new', 'qualification', 'open', 'assigned'].includes(ticket.status)) {
      return list.filter((a) => a.status !== 'in_progress')
    }
    return list
  }, [ticket, canTransition, canTransitionAll])

  if (isLoading) return <LoadingBlock />
  if (isError || !ticket) {
    return <ErrorState message="Ticket introuvable ou accès refusé." onRetry={() => refetch()} />
  }

  const isRequester = ticket.requester?.id === user?.id
  const canRate = ticket.csat === null && ticket.satisfaction_score === null && (isRequester || canViewAll) && (ticket.status === 'resolved' || ticket.status === 'closed')
  const showTakeOwn = canViewAll && ['new', 'qualification', 'open', 'assigned'].includes(ticket.status)
  const actionButtons = (
    <div className="flex flex-wrap items-center gap-2">
      {canApprove && ticket.approval_status === 'pending' && (
        <>
          <button className="btn-primary btn-sm" onClick={() => { setApprovalNote(''); setApproveOpen(true) }}><CheckCircle2 className="h-3.5 w-3.5" /> Approuver</button>
          <button className="btn-secondary btn-sm" onClick={() => { setApprovalNote(''); setRejectOpen(true) }}><XCircle className="h-3.5 w-3.5" /> Refuser</button>
        </>
      )}
      {canAssign && <button className="btn-secondary btn-sm" onClick={openAssign}><UserCheck className="h-3.5 w-3.5" /> Affecter</button>}
      {canAssign && ticket.assignee && <button className="btn-secondary btn-sm" onClick={openTransfer}><ArrowLeftRight className="h-3.5 w-3.5" /> Transférer</button>}
      {canTransitionAll && !ticket.is_major && <button className="btn-secondary btn-sm" onClick={() => setEscalateOpen(true)}><AlertTriangle className="h-3.5 w-3.5" /> Escalader</button>}
      {canAssign && !ticket.assignee && (
        <button className="btn-secondary btn-sm" onClick={() => action.mutate({ fn: () => api(`/tickets/${id}/auto-assign/`, { method: 'POST' }), ok: 'Affectation automatique effectuée.' })}>
          <Sparkles className="h-3.5 w-3.5" /> Auto-assigner
        </button>
      )}
      {canMerge && <button className="btn-secondary btn-sm" onClick={() => setMergeOpen(true)}><GitMerge className="h-3.5 w-3.5" /> Fusionner</button>}
      <button className="btn-secondary btn-sm" onClick={() => setRelOpen(true)}><ArrowRightLeft className="h-3.5 w-3.5" /> Relation</button>
    </div>
  )

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <button onClick={() => navigate(-1)} className="inline-flex items-center gap-1.5 rounded-lg px-1.5 py-1 text-xs font-medium text-zinc-500 transition hover:text-zinc-900 dark:hover:text-zinc-200">
          <ArrowLeft className="h-3.5 w-3.5" /> Retour
        </button>
        <span className="font-mono text-[11px] text-zinc-400">{ticket.number}</span>
      </div>

      {ticket.merged_into_number && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200">
          <AlertTriangle className="h-4 w-4 shrink-0" /> Ce ticket a été fusionné dans <strong>{ticket.merged_into_number}</strong>. Consultez le ticket cible pour le suivi.
        </div>
      )}
      {!isRequester && ticket.requester && ticket.status !== 'closed' && ticket.status !== 'resolved' && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/60 dark:text-red-200">
          <AlertTriangle className="h-4 w-4 shrink-0" /> Ce ticket a été créé par <strong>{ticket.requester.name}</strong> ({ticket.requester.email}) et non par vous.
        </div>
      )}

      {/* En-tête ticket */}
      <div className="card mb-5 overflow-hidden">
        <div className="p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="mr-1 font-mono text-xs font-semibold tracking-tight text-zinc-400">{ticket.number}</span>
                <TypeBadge type={ticket.type} />
                <PriorityBadge priority={ticket.priority} />
                <StatusBadge status={ticket.status} />
                {ticket.is_major && <Badge tone="red"><AlertTriangle className="h-3 w-3" /> Incident majeur</Badge>}
                {ticket.approval_status && ticket.approval_status !== 'none' && (
                  <Badge tone={APPROVAL_TONES[ticket.approval_status] || 'neutral'}>{APPROVAL_LABELS[ticket.approval_status] || ticket.approval_status}</Badge>
                )}
                {ticket.is_overdue && <Badge tone="red"><AlertTriangle className="h-3 w-3" /> SLA dépassé</Badge>}
                {sla?.paused && <Badge tone="amber"><Clock className="h-3 w-3" /> SLA en pause</Badge>}
              </div>
              <h1 className="mt-2.5 text-[21px] font-semibold leading-snug tracking-tight text-zinc-900 dark:text-zinc-50">{ticket.title}</h1>
              <p className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-zinc-500">
                <span className="inline-flex items-center gap-1.5"><Avatar name={ticket.requester?.name} size="sm" className="!h-5 !w-5 !text-[9px]" /> {ticket.requester?.name}</span>
                <span className="text-zinc-300 dark:text-zinc-700">·</span>
                <span>Créé le {fmtDate(ticket.created_at)}</span>
                <span className="text-zinc-300 dark:text-zinc-700">·</span>
                <span>Modifié {fmtRelative(ticket.updated_at)}</span>
              </p>
            </div>
            <div className="flex flex-col items-start gap-2 sm:items-end">
              {canTransition && (
                <div className="flex flex-wrap gap-2">
                  {showTakeOwn && (
                    <button className="btn-primary btn-sm" disabled={action.isPending} onClick={takeOwn}>
                      <CheckCircle2 className="h-3.5 w-3.5" /> Prendre en charge
                    </button>
                  )}
                  {nextActions.map((a) => (
                    <button
                      key={a.status}
                      disabled={action.isPending}
                      onClick={() => doTransition(a.status)}
                      className={cn('btn-sm', a.primary && !showTakeOwn ? 'btn-primary' : 'btn-secondary')}
                    >
                      {a.status === 'resolved' && <CheckCircle2 className="h-3.5 w-3.5" />}
                      {a.status === 'pending' && <Clock className="h-3.5 w-3.5" />}
                      {a.status === 'closed' && <XCircle className="h-3.5 w-3.5" />}
                      {a.label}
                    </button>
                  ))}
                </div>
              )}
              {actionButtons}
            </div>
          </div>
        </div>

        {sla && (
          <div className="grid gap-4 border-t bg-zinc-50/70 px-5 py-4 dark:bg-zinc-800/25 sm:grid-cols-3 sm:px-6">
            <SlaCell label="Politique SLA">
              <span className="flex items-center gap-1.5"><Timer className="h-3.5 w-3.5 text-brand-600 dark:text-brand-400" /> {sla.policy}</span>
              {sla.paused && <p className="mt-1 text-[11px] font-normal text-amber-700 dark:text-amber-400">Compteur suspendu — en attente</p>}
            </SlaCell>
            <SlaCell
              label="Prise en charge"
              tone={sla.response_breached && !ticket.first_response_at ? 'danger' : ticket.first_response_at && sla.response_met ? 'success' : 'default'}
            >
              {ticket.first_response_at
                ? `Faite le ${fmtDate(ticket.first_response_at)}`
                : sla.response_breached
                  ? 'Dépassée'
                  : `Échéance ${fmtDate(sla.response_due_at)}`}
              {!ticket.first_response_at && !sla.response_breached && sla.remaining_response_seconds !== null && (
                <p className="mt-0.5 text-[11px] font-normal text-zinc-500">Reste {fmtDuration(sla.remaining_response_seconds)}</p>
              )}
            </SlaCell>
            <SlaCell
              label="Résolution"
              tone={ticket.resolved_at ? (sla.resolution_met ? 'success' : 'danger') : (sla.resolution_breached || ticket.is_overdue ? 'danger' : 'default')}
            >
              {ticket.resolved_at ? (
                <>Résolu le {fmtDate(ticket.resolved_at)} <span className="font-normal">({sla.resolution_met ? 'conforme' : 'hors délai'})</span></>
              ) : sla.resolution_breached || ticket.is_overdue ? (
                `Dépassée (${fmtDate(sla.resolution_due_at)})`
              ) : (
                <>
                  Échéance {fmtDate(sla.resolution_due_at)}
                  <p className="mt-0.5 flex items-center gap-1 font-mono text-[12px] font-semibold text-brand-700 dark:text-brand-300">
                    <Clock className="h-3.5 w-3.5" /> reste {fmtDuration(sla.remaining_resolution_seconds)}
                  </p>
                </>
              )}
              {sla.paused_seconds > 0 && <p className="mt-0.5 text-[11px] font-normal text-zinc-500">Temps de pause cumulé : {fmtDuration(sla.paused_seconds)}</p>}
            </SlaCell>
          </div>
        )}
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        {/* Colonne principale */}
        <div className="space-y-5 lg:col-span-2">
          <div className="card p-5 sm:p-6">
            <div className="mb-2 flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-zinc-100 text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400"><Info className="h-3.5 w-3.5" /></span>
              <h2 className="text-[13.5px] font-semibold">Description</h2>
            </div>
            <p className="whitespace-pre-line text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">{ticket.description}</p>
            {ticket.service_name && (
              <div className="mt-4 rounded-xl border bg-zinc-50/70 p-3.5 dark:bg-zinc-800/30">
                <p className="mb-2 flex flex-wrap items-center gap-2 text-xs font-semibold uppercase tracking-wide text-zinc-500">
                  <LayoutGrid className="h-3.5 w-3.5" /> Service demandé : {ticket.service_name}
                  {ticket.approval_status !== 'none' && <Badge tone={APPROVAL_TONES[ticket.approval_status] || 'neutral'}>{APPROVAL_LABELS[ticket.approval_status]}</Badge>}
                </p>
                {ticket.service_fields?.length > 0 && (
                  <dl className="grid gap-2 sm:grid-cols-2">
                    {ticket.service_fields.map((f: any) => {
                      const value = ticket.service_data?.[f.key]
                      const display = typeof value === 'boolean' ? (value ? 'Oui' : 'Non') : (value === undefined || value === null || value === '' ? '—' : String(value))
                      return (
                        <div key={f.key} className="rounded-lg border bg-white px-3 py-2 dark:bg-zinc-900">
                          <dt className="text-[11px] text-zinc-500">{f.label}</dt>
                          <dd className="mt-0.5 whitespace-pre-line text-[13px]">{display}</dd>
                        </div>
                      )
                    })}
                  </dl>
                )}
                {ticket.approval_note && (
                  <p className="mt-2 text-xs text-zinc-500">
                    {ticket.approval_status === 'rejected' ? 'Motif du refus' : 'Note de validation'} : {ticket.approval_note}
                    {ticket.approved_by_name ? ` — ${ticket.approved_by_name}` : ''}
                  </p>
                )}
              </div>
            )}
            {ticket.tags?.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-1.5">
                {ticket.tags.map((t: string) => <span key={t} className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-[11px] text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">#{t}</span>)}
              </div>
            )}
            {ticket.assets_info?.length > 0 && (
              <div className="mt-4 border-t pt-3.5">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-zinc-400">Actifs concernés</p>
                <div className="flex flex-wrap gap-1.5">
                  {ticket.assets_info.map((a: any) => (
                    <span key={a.id} className="rounded-lg border bg-zinc-50/60 px-2.5 py-1 text-xs dark:bg-zinc-800/40"><span className="font-mono text-zinc-500">{a.asset_tag}</span> · {a.name}</span>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="card p-5 sm:p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-[13.5px] font-semibold"><MessageSquare className="h-4 w-4 text-zinc-400" /> Conversation <span className="text-xs font-normal text-zinc-400">({ticket.comments.length})</span></h2>
            </div>
            <div className="space-y-3">
              {ticket.comments.length === 0 && <p className="rounded-xl border border-dashed px-4 py-6 text-center text-sm text-zinc-500">Aucun commentaire pour le moment.</p>}
              {ticket.comments.map((c: any) => (
                <div key={c.id} className={cn(
                  'rounded-xl border p-3.5',
                  c.is_internal
                    ? 'border-amber-200 bg-amber-50/70 dark:border-amber-900/70 dark:bg-amber-950/25'
                    : 'border-zinc-200/80 bg-white dark:border-zinc-800 dark:bg-zinc-900',
                )}>
                  <div className="mb-1.5 flex flex-wrap items-center gap-2">
                    <Avatar name={c.author?.name} size="sm" />
                    <span className="text-[13px] font-medium">{c.author?.name}</span>
                    {c.is_internal && <Badge tone="amber"><Lock className="h-3 w-3" /> Note interne</Badge>}
                    <span className="ml-auto text-[11px] text-zinc-400" title={fmtDate(c.created_at)}>{fmtRelative(c.created_at)}</span>
                  </div>
                  <p className="whitespace-pre-line text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">{c.body}</p>
                  {c.attachments?.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1.5">
                      {c.attachments.map((a: any) => (
                        <button key={a.id} onClick={() => downloadFile(`/attachments/${a.id}/download/`, undefined, a.filename)} className="flex items-center gap-1 rounded-lg border bg-white px-2 py-1 text-xs transition hover:border-brand-300 dark:bg-zinc-900">
                          <Download className="h-3 w-3" /> {a.filename}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>

            {canComment && (
              <form onSubmit={submitComment} className="mt-4 border-t pt-4">
                <textarea
                  className={cn('input min-h-[96px] resize-y', internal && 'border-amber-300 bg-amber-50/40 focus:border-amber-500 focus:ring-amber-500/10 dark:border-amber-800 dark:bg-amber-950/20')}
                  placeholder={internal ? 'Note interne visible uniquement par les agents…' : 'Écrire un commentaire…'}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                />
                {commentFiles.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {commentFiles.map((f, i) => (
                      <span key={i} className="flex items-center gap-1 rounded-lg border bg-zinc-50 px-2 py-1 text-xs dark:bg-zinc-800">
                        <Paperclip className="h-3 w-3" /> {f.name}
                        <button type="button" onClick={() => setCommentFiles(commentFiles.filter((_, j) => j !== i))}><XCircle className="h-3 w-3" /></button>
                      </span>
                    ))}
                  </div>
                )}
                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-3">
                    {canViewAll && (
                      <label className="flex cursor-pointer items-center gap-1.5 rounded-lg px-1 py-1 text-xs font-medium text-zinc-600 transition hover:text-amber-800 dark:text-zinc-300">
                        <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-amber-600 focus:ring-amber-500" checked={internal} onChange={(e) => setInternal(e.target.checked)} />
                        <Lock className="h-3 w-3" /> Note interne
                      </label>
                    )}
                    {canAttach && (
                      <label className="flex cursor-pointer items-center gap-1.5 rounded-lg px-1 py-1 text-xs font-medium text-zinc-600 transition hover:text-brand-700 dark:text-zinc-300">
                        <Paperclip className="h-3.5 w-3.5" /> Joindre
                        <input type="file" multiple className="hidden" onChange={(e) => { setCommentFiles((prev) => [...prev, ...Array.from(e.target.files || [])]); e.target.value = '' }} />
                      </label>
                    )}
                  </div>
                  <button type="submit" className={cn('btn-sm', internal ? 'btn bg-amber-600 text-white hover:bg-amber-700' : 'btn-primary')} disabled={action.isPending || (!comment.trim() && commentFiles.length === 0)}>
                    <Send className="h-3.5 w-3.5" /> {internal ? 'Ajouter la note' : 'Envoyer'}
                  </button>
                </div>
              </form>
            )}
          </div>

          {canRate && (
            <div className="card border-brand-200 p-5 dark:border-brand-900">
              <h2 className="mb-1 flex items-center gap-1.5 text-sm font-semibold"><Star className="h-4 w-4 text-amber-500" /> Évaluez la qualité du support</h2>
              <p className="mb-2 text-xs text-zinc-500">Votre avis nous aide à améliorer le service.</p>
              <div className="flex items-center gap-1">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button key={n} onClick={() => rate(n)} disabled={action.isPending} className="rounded-md p-1 text-zinc-300 transition hover:text-amber-400 disabled:opacity-50" title={`${n} / 5`}>
                    <Star className="h-6 w-6 fill-current" />
                  </button>
                ))}
              </div>
              <input className="input mt-2" placeholder="Commentaire (optionnel)" value={csatComment} onChange={(e) => setCsatComment(e.target.value)} />
            </div>
          )}
          {ticket.csat && (
            <div className="card p-4 text-sm">
              <p className="flex items-center gap-1.5 font-medium"><Star className="h-4 w-4 text-amber-500" /> Évaluation du demandeur : {ticket.csat.score}/5</p>
              {ticket.csat.comment && <p className="mt-1 text-xs text-zinc-500">« {ticket.csat.comment} »</p>}
            </div>
          )}

          <div className="card p-4 sm:p-5">
            <button className="flex w-full items-center justify-between text-sm font-semibold" onClick={() => setShowHistory((v) => !v)}>
              <span className="flex items-center gap-1.5"><History className="h-4 w-4 text-zinc-400" /> Historique des actions <span className="text-xs font-normal text-zinc-400">({ticket.history.length})</span></span>
              <span className="rounded-md px-2 py-1 text-xs font-medium text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800">{showHistory ? 'Masquer' : 'Afficher'}</span>
            </button>
            {showHistory && (
              <ol className="mt-4 space-y-3 border-l border-zinc-200 pl-4 dark:border-zinc-800">
                {[...ticket.history].reverse().map((h: any) => (
                  <li key={h.id} className="relative text-xs">
                    <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-brand-400 ring-2 ring-white dark:ring-zinc-900" />
                    <span className="font-medium text-zinc-700 dark:text-zinc-200">{ACTION_LABELS[h.action] || h.action}</span>
                    {h.field && h.action !== 'created' && <span className="text-zinc-500"> · {h.field}</span>}
                    {h.old_value || h.new_value ? (
                      <span className="block text-zinc-500">
                        {h.old_value && <span className="line-through">{h.old_value}</span>}
                        {h.old_value && h.new_value && ' → '}
                        {h.new_value && <span className="text-zinc-700 dark:text-zinc-300">{h.new_value}</span>}
                      </span>
                    ) : null}
                    <span className="block text-[11px] text-zinc-400">{h.actor_name} · {fmtDate(h.created_at)}</span>
                  </li>
                ))}
              </ol>
            )}
          </div>
        </div>

        {/* Colonne latérale */}
        <div className="space-y-5">
          <div className="card p-4 sm:p-5">
            <h3 className="mb-3 text-[13.5px] font-semibold">Informations</h3>
            <dl className="space-y-2.5 text-sm">
              <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Demandeur</dt><dd className="flex min-w-0 items-center gap-1.5 text-right"><Avatar name={ticket.requester?.name} size="sm" /><span className="truncate">{ticket.requester?.name}</span></dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Agent</dt><dd className="flex min-w-0 items-center gap-1.5 text-right">{ticket.assignee ? <><Avatar name={ticket.assignee.name} size="sm" /><span className="truncate">{ticket.assignee.name}</span></> : <span className="text-xs text-zinc-400">Non assigné</span>}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Département</dt><dd className="text-[13px]">{ticket.requester_department || '—'}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Équipe</dt><dd className="text-[13px]">{ticket.team_name || '—'}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Criticité</dt><dd className="text-[13px]">{CRITICALITY_LABELS[ticket.criticality] || '—'}</dd></div>
              {ticket.service_name && <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Service</dt><dd className="text-right text-[13px]">{ticket.service_name}</dd></div>}
              {ticket.approval_status && ticket.approval_status !== 'none' && (
                <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Approbation</dt><dd><Badge tone={APPROVAL_TONES[ticket.approval_status] || 'neutral'}>{APPROVAL_LABELS[ticket.approval_status]}</Badge></dd></div>
              )}
              <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Catégorie</dt><dd className="text-right text-[13px]">{ticket.category_name || '—'}{ticket.subcategory_name ? ` / ${ticket.subcategory_name}` : ''}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Urgence / Impact</dt><dd className="text-[13px]">{ticket.urgency} / {ticket.impact}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Source</dt><dd className="text-[13px]">{{ portal: 'Portail', agent: 'Agent', ai: 'Assistant IA', email: 'Email' }[ticket.source as string] || ticket.source}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Réouvertures</dt><dd className="text-[13px] tabular-nums">{ticket.reopened_count}</dd></div>
              {ticket.problem && <div className="flex items-center justify-between gap-2"><dt className="text-xs text-zinc-500">Problème</dt><dd><Link to="/problemes" className="link text-[13px]">Voir le problème</Link></dd></div>}
            </dl>
            {ticket.attachments?.length > 0 && (
              <div className="mt-4 border-t pt-3.5">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-zinc-400">Pièces jointes ({ticket.attachments.length})</p>
                <div className="space-y-1.5">
                  {ticket.attachments.map((a: any) => (
                    <button key={a.id} onClick={() => downloadFile(`/attachments/${a.id}/download/`, undefined, a.filename)} className="flex w-full items-center gap-2 rounded-lg border px-2.5 py-2 text-left text-xs transition hover:border-brand-300 hover:bg-brand-50/50 dark:hover:bg-brand-950/30">
                      <Download className="h-3.5 w-3.5 shrink-0 text-zinc-400" />
                      <span className="truncate">{a.filename}</span>
                      <span className="ml-auto shrink-0 text-zinc-400">{(a.size / 1024).toFixed(0)} Ko</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
            {canAttach && (
              <label className="mt-3 flex cursor-pointer items-center justify-center gap-1.5 rounded-xl border border-dashed px-3 py-2.5 text-xs font-medium text-zinc-500 transition hover:border-brand-400 hover:bg-brand-50/40 hover:text-brand-700 dark:hover:bg-brand-950/20">
                <Paperclip className="h-3.5 w-3.5" /> Ajouter une pièce jointe
                <input type="file" multiple className="hidden" onChange={(e) => { uploadAttachments(e.target.files); e.target.value = '' }} />
              </label>
            )}
          </div>

          {insights && (
            <div className="card p-4 sm:p-5">
              <h3 className="mb-3 flex items-center gap-1.5 text-[13.5px] font-semibold"><Bot className="h-4 w-4 text-brand-600 dark:text-brand-400" /> Assistance IA</h3>
              <div className="space-y-3 text-sm">
                <div>
                  <p className="mb-1 text-[10.5px] font-semibold uppercase tracking-wide text-zinc-400">Résumé automatique</p>
                  <p className="text-xs leading-relaxed text-zinc-600 dark:text-zinc-300">{insights.summary}</p>
                </div>
                <div className="flex items-center justify-between rounded-lg bg-zinc-50/80 px-2.5 py-2 dark:bg-zinc-800/40">
                  <span className="text-xs text-zinc-500">Sentiment du demandeur</span>
                  {insights.sentiment.label === 'positive' && <Badge tone="green">Positif</Badge>}
                  {insights.sentiment.label === 'negative' && <Badge tone="red">Négatif</Badge>}
                  {insights.sentiment.label === 'neutral' && <Badge tone="neutral">Neutre</Badge>}
                </div>
                {canViewAll && insights.suggestion && (
                  <div className="rounded-xl border bg-zinc-50/70 p-3 text-xs dark:bg-zinc-800/40">
                    <p className="mb-1 font-semibold">Suggestion (à valider)</p>
                    <p className="text-zinc-500">Catégorie : <strong className="text-zinc-700 dark:text-zinc-200">{insights.suggestion.category?.name || '—'}</strong> · Priorité : <strong className="text-zinc-700 dark:text-zinc-200">{PRIORITY_LABELS[insights.suggestion.priority] || insights.suggestion.priority}</strong></p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {insights.suggestion.category?.id && ticket.category !== insights.suggestion.category.id && (
                        <button className="btn-secondary btn-sm" onClick={() => applySuggestion('category', insights.suggestion.category.id)}>Appliquer la catégorie</button>
                      )}
                      {insights.suggestion.priority && ticket.priority !== insights.suggestion.priority && (
                        <button className="btn-secondary btn-sm" onClick={() => applySuggestion('priority', insights.suggestion.priority)}>Appliquer la priorité</button>
                      )}
                    </div>
                  </div>
                )}
                {insights.similar_tickets?.length > 0 && (
                  <div>
                    <p className="mb-1 text-[10.5px] font-semibold uppercase tracking-wide text-zinc-400">Tickets similaires</p>
                    <ul className="space-y-0.5">
                      {insights.similar_tickets.map((s: any) => (
                        <li key={s.id}>
                          <Link to={`/tickets/${s.id}`} className="block rounded-lg px-2 py-1.5 text-xs transition hover:bg-zinc-100 dark:hover:bg-zinc-800">
                            <span className="font-mono text-zinc-500">{s.number}</span> · {s.title}
                          </Link>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {insights.suggested_articles?.length > 0 && (
                  <div>
                    <p className="mb-1 text-[10.5px] font-semibold uppercase tracking-wide text-zinc-400">Articles suggérés</p>
                    <ul className="space-y-0.5">
                      {insights.suggested_articles.map((a: any) => (
                        <li key={a.id}>
                          <Link to={`/connaissances?article=${a.id}`} className="flex items-start gap-1.5 rounded-lg px-2 py-1.5 text-xs transition hover:bg-zinc-100 dark:hover:bg-zinc-800">
                            <ThumbsUp className="mt-0.5 h-3 w-3 shrink-0 text-emerald-500" /> {a.title}
                          </Link>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          )}

          {(ticket.relations?.outgoing?.length > 0 || ticket.relations?.incoming?.length > 0) && (
            <div className="card p-4 sm:p-5">
              <h3 className="mb-2.5 text-[13.5px] font-semibold">Relations</h3>
              <ul className="space-y-2 text-xs">
                {ticket.relations.outgoing.map((r: any) => (
                  <li key={`o${r.id}`} className="flex items-center gap-1.5"><Badge tone="neutral">{r.relation_type}</Badge><Link to={`/tickets/${r.to_ticket}`} className="link font-mono">{r.to_number}</Link><span className="truncate text-zinc-500">{r.to_title}</span></li>
                ))}
                {ticket.relations.incoming.map((r: any) => (
                  <li key={`i${r.id}`} className="flex items-center gap-1.5"><Badge tone="neutral">lié par</Badge><Link to={`/tickets/${r.from_ticket}`} className="link font-mono">{r.from_number}</Link></li>
                ))}
              </ul>
            </div>
          )}
          {ticket.merged_ticket_numbers?.length > 0 && (
            <div className="card p-4 sm:p-5">
              <h3 className="mb-2 text-[13.5px] font-semibold">Tickets fusionnés ({ticket.merged_ticket_numbers.length})</h3>
              <p className="text-xs text-zinc-500">{ticket.merged_ticket_numbers.join(', ')}</p>
            </div>
          )}
        </div>
      </div>

      {/* Modal approbation */}
      <Modal
        open={approveOpen}
        onClose={() => setApproveOpen(false)}
        title="Approuver la demande de service"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setApproveOpen(false)}>Annuler</button>
            <button className="btn-primary" onClick={() => submitApproval('approve')} disabled={action.isPending}>Approuver</button>
          </>
        }
      >
        <div className="space-y-3">
          <p className="text-sm text-zinc-600 dark:text-zinc-300">La demande {ticket.number} sera validée et le demandeur sera notifié.</p>
          <Field label="Note de validation (optionnel)">
            <textarea className="input min-h-[80px]" value={approvalNote} onChange={(e) => setApprovalNote(e.target.value)} placeholder="Précisions transmises au demandeur…" />
          </Field>
        </div>
      </Modal>

      {/* Modal refus */}
      <Modal
        open={rejectOpen}
        onClose={() => setRejectOpen(false)}
        title="Refuser la demande de service"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setRejectOpen(false)}>Annuler</button>
            <button className="btn-primary !bg-red-600 hover:!bg-red-700" onClick={() => submitApproval('reject')} disabled={action.isPending}>Refuser la demande</button>
          </>
        }
      >
        <div className="space-y-3">
          <p className="text-sm text-zinc-600 dark:text-zinc-300">La demande {ticket.number} sera refusée et clôturée. Le demandeur recevra le motif du refus.</p>
          <Field label="Motif du refus" required>
            <textarea className="input min-h-[80px]" value={approvalNote} onChange={(e) => setApprovalNote(e.target.value)} placeholder="Motif du refus…" />
          </Field>
        </div>
      </Modal>

      {/* Modal affectation */}
      <Modal
        open={assignOpen}
        onClose={() => setAssignOpen(false)}
        title="Affecter le ticket"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setAssignOpen(false)}>Annuler</button>
            <button className="btn-primary" onClick={submitAssign} disabled={action.isPending}>Enregistrer</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Équipe">
            <select className="input" value={assignTeam} onChange={(e) => setAssignTeam(e.target.value)}>
              <option value="">— Aucune / inchangée —</option>
              {(teams.data || []).filter((t: any) => t.is_active).map((t: any) => <option key={t.id} value={t.id}>{t.name} ({t.open_tickets} ouverts)</option>)}
            </select>
          </Field>
          <Field label="Agent">
            <select className="input" value={assignAgent} onChange={(e) => { setAssignAgent(e.target.value); if (!assignTeam) { const ag = (agents.data || []).find((a: any) => String(a.id) === e.target.value); if (ag?.teams?.[0]) setAssignTeam('') } }}>
              <option value="">— Non assigné —</option>
              {(agents.data || []).map((a: any) => <option key={a.id} value={a.id}>{a.name} — {a.role === 'support_manager' ? 'Resp. support' : a.role.replace('agent_', 'Agent ').toUpperCase()}</option>)}
            </select>
          </Field>
          <p className="text-xs text-zinc-500">L'agent affecté reçoit une notification. Le SLA de prise en charge reste suivi.</p>
        </div>
      </Modal>

      {/* Modal escalade */}
      <Modal
        open={escalateOpen}
        onClose={() => setEscalateOpen(false)}
        title="Escalader le ticket"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setEscalateOpen(false)}>Annuler</button>
            <button className="btn-primary" onClick={submitEscalate} disabled={action.isPending}>Escalader</button>
          </>
        }
      >
        <div className="space-y-3">
          <p className="text-sm text-zinc-600 dark:text-zinc-300">
            Le ticket {ticket.number} sera marqué comme <strong>incident majeur</strong> (criticité critique). L'encadrement et les responsables d'équipe seront notifiés.
          </p>
          <Field label="Motif de l'escalade">
            <textarea className="input min-h-[80px]" placeholder="Impact étendu, plusieurs utilisateurs bloqués…" value={escalateReason} onChange={(e) => setEscalateReason(e.target.value)} />
          </Field>
        </div>
      </Modal>

      {/* Modal transfert */}
      <Modal
        open={transferOpen}
        onClose={() => setTransferOpen(false)}
        title="Transférer le ticket"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setTransferOpen(false)}>Annuler</button>
            <button className="btn-primary" onClick={submitTransfer} disabled={!transferAgent || action.isPending}>Transférer</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Technicien cible" required>
            <select className="input" value={transferAgent} onChange={(e) => setTransferAgent(e.target.value)}>
              <option value="">— Sélectionner —</option>
              {(agents.data || []).filter((a: any) => a.id !== ticket.assignee?.id).map((a: any) => (
                <option key={a.id} value={a.id}>{a.name}</option>
              ))}
            </select>
          </Field>
          <Field label="Note interne (optionnel)">
            <textarea className="input min-h-[70px]" placeholder="Contexte, compétence requise…" value={transferNote} onChange={(e) => setTransferNote(e.target.value)} />
          </Field>
        </div>
      </Modal>

      {/* Modal fusion */}
      <Modal
        open={mergeOpen}
        onClose={() => setMergeOpen(false)}
        title="Fusionner ce ticket"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setMergeOpen(false)}>Annuler</button>
            <button className="btn-primary" onClick={submitMerge} disabled={!mergeTarget || action.isPending}>Fusionner dans {mergeTarget?.number || '…'}</button>
          </>
        }
      >
        <p className="mb-2 text-xs text-zinc-500">Ce ticket ({ticket.number}) sera fermé et rattaché au ticket cible. Commentaires et pièces jointes seront déplacés.</p>
        <input className="input mb-2" placeholder="Rechercher le ticket cible (n° ou titre)…" value={mergeSearch} onChange={(e) => setMergeSearch(e.target.value)} />
        <div className="max-h-60 space-y-1 overflow-y-auto">
          {(searchTickets.data?.results || []).map((t: any) => (
            <button key={t.id} onClick={() => setMergeTarget(t)} className={cn('flex w-full items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm transition', mergeTarget?.id === t.id ? 'border-brand-500 bg-brand-50 dark:bg-brand-950/40' : 'hover:bg-zinc-50 dark:hover:bg-zinc-800')}>
              <span className="font-mono text-xs text-zinc-500">{t.number}</span>
              <span className="flex-1 truncate">{t.title}</span>
              <StatusBadge status={t.status} />
            </button>
          ))}
          {mergeSearch.trim().length > 1 && searchTickets.data?.results?.length === 0 && <p className="py-3 text-center text-xs text-zinc-500">Aucun ticket trouvé.</p>}
        </div>
      </Modal>

      {/* Modal relation */}
      <Modal
        open={relOpen}
        onClose={() => setRelOpen(false)}
        title="Ajouter une relation"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setRelOpen(false)}>Annuler</button>
            <button className="btn-primary" onClick={submitRelation} disabled={!relTarget || action.isPending}>Ajouter</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Type de relation">
            <select className="input" value={relType} onChange={(e) => setRelType(e.target.value)}>
              <option value="related">Lié</option>
              <option value="duplicate">Doublon</option>
              <option value="blocks">Bloque</option>
              <option value="blocked_by">Bloqué par</option>
            </select>
          </Field>
          <Field label="Ticket">
            <input className="input" placeholder="Rechercher un ticket…" value={relSearch} onChange={(e) => setRelSearch(e.target.value)} />
          </Field>
          <div className="max-h-52 space-y-1 overflow-y-auto">
            {(searchTickets.data?.results || []).filter((t: any) => t.id !== ticket.id).map((t: any) => (
              <button key={t.id} onClick={() => setRelTarget(t)} className={cn('flex w-full items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm transition', relTarget?.id === t.id ? 'border-brand-500 bg-brand-50 dark:bg-brand-950/40' : 'hover:bg-zinc-50 dark:hover:bg-zinc-800')}>
                <span className="font-mono text-xs text-zinc-500">{t.number}</span>
                <span className="flex-1 truncate">{t.title}</span>
              </button>
            ))}
          </div>
        </div>
      </Modal>
    </div>
  )
}
