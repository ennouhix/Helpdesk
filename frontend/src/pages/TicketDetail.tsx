import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  AlertTriangle, ArrowLeft, ArrowRightLeft, Bot, CheckCircle2, Clock, Download, GitMerge, History,
  Lock, MessageSquare, Paperclip, Send, Sparkles, Star, ThumbsUp, UserCheck, XCircle,
} from 'lucide-react'
import { api, downloadFile } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useAgents, useTeams } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Avatar, Badge, ErrorState, Field, LoadingBlock, Modal, PriorityBadge, StatusBadge, TypeBadge } from '../components/ui'
import { cn, fmtDate, fmtDuration, fmtRelative, PRIORITY_LABELS, STATUS_LABELS, TYPE_LABELS } from '../lib/utils'

const NEXT_ACTIONS: Record<string, { status: string; label: string; primary?: boolean }[]> = {
  new: [
    { status: 'in_progress', label: 'Prendre en charge', primary: true },
    { status: 'pending', label: 'Mettre en attente' },
    { status: 'resolved', label: 'Résoudre' },
  ],
  open: [
    { status: 'in_progress', label: 'Prendre en charge', primary: true },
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
  const canTransition = hasPerm('ticket.transition') || hasPerm('ticket.reopen')
  const canComment = hasPerm('ticket.comment')
  const canMerge = hasPerm('ticket.merge')
  const canAttach = hasPerm('ticket.attach')

  const [comment, setComment] = useState('')
  const [internal, setInternal] = useState(false)
  const [commentFiles, setCommentFiles] = useState<File[]>([])
  const [assignOpen, setAssignOpen] = useState(false)
  const [assignAgent, setAssignAgent] = useState('')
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
    if (!canViewAll) return list.filter((a) => a.status === 'open')
    if (['new', 'open'].includes(ticket.status)) return list.filter((a) => a.status !== 'in_progress')
    return list
  }, [ticket, canTransition, canViewAll])

  if (isLoading) return <LoadingBlock />
  if (isError || !ticket) {
    return <ErrorState message="Ticket introuvable ou accès refusé." onRetry={() => refetch()} />
  }

  const isRequester = ticket.requester?.id === user?.id
  const canRate = ticket.csat === null && ticket.satisfaction_score === null && (isRequester || canViewAll) && (ticket.status === 'resolved' || ticket.status === 'closed')

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <button onClick={() => navigate(-1)} className="btn-ghost btn-sm"><ArrowLeft className="h-3.5 w-3.5" /> Retour</button>
        <div className="flex flex-wrap items-center gap-2">
          {canAssign && <button className="btn-secondary btn-sm" onClick={openAssign}><UserCheck className="h-3.5 w-3.5" /> Affecter</button>}
          {canAssign && !ticket.assignee && <button className="btn-secondary btn-sm" onClick={() => action.mutate({ fn: () => api(`/tickets/${id}/auto-assign/`, { method: 'POST' }), ok: 'Affectation automatique effectuée.' })}><Sparkles className="h-3.5 w-3.5" /> Auto-assigner</button>}
          {canMerge && <button className="btn-secondary btn-sm" onClick={() => setMergeOpen(true)}><GitMerge className="h-3.5 w-3.5" /> Fusionner</button>}
          <button className="btn-secondary btn-sm" onClick={() => setRelOpen(true)}><ArrowRightLeft className="h-3.5 w-3.5" /> Relation</button>
        </div>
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

      <div className="card mb-5 p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="font-mono text-sm font-semibold text-zinc-500">{ticket.number}</span>
              <TypeBadge type={ticket.type} />
              <PriorityBadge priority={ticket.priority} />
              <StatusBadge status={ticket.status} />
              {ticket.is_overdue && <Badge tone="red"><AlertTriangle className="h-3 w-3" /> SLA dépassé</Badge>}
              {sla?.paused && <Badge tone="amber"><Clock className="h-3 w-3" /> SLA en pause</Badge>}
            </div>
            <h1 className="mt-2 text-xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">{ticket.title}</h1>
            <p className="mt-1 text-xs text-zinc-500">Créé le {fmtDate(ticket.created_at)} par {ticket.requester?.name} · Dernière modification {fmtRelative(ticket.updated_at)}</p>
          </div>
          {canTransition && (
            <div className="flex flex-wrap gap-2">
              {canViewAll && ['new', 'open'].includes(ticket.status) && (
                <button className="btn-primary btn-sm" disabled={action.isPending} onClick={takeOwn}><CheckCircle2 className="h-3.5 w-3.5" /> Prendre en charge</button>
              )}
              {nextActions.map((a) => (
                <button
                  key={a.status}
                  disabled={action.isPending}
                  onClick={() => doTransition(a.status)}
                  className={cn('btn-sm', a.primary ? 'btn-primary' : 'btn-secondary')}
                >
                  {a.status === 'resolved' && <CheckCircle2 className="h-3.5 w-3.5" />}
                  {a.status === 'pending' && <Clock className="h-3.5 w-3.5" />}
                  {a.status === 'closed' && <XCircle className="h-3.5 w-3.5" />}
                  {a.label}
                </button>
              ))}
            </div>
          )}
        </div>

        {sla && (
          <div className="mt-4 grid gap-2 rounded-xl border bg-zinc-50/70 p-3.5 text-sm dark:bg-zinc-800/40 sm:grid-cols-3">
            <div>
              <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-500">Politique SLA</p>
              <p className="mt-0.5 font-medium">{sla.policy}</p>
            </div>
            <div>
              <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-500">Prise en charge</p>
              <p className={cn('mt-0.5 font-medium', sla.response_breached && 'text-red-600')}>
                {ticket.first_response_at ? `Faite le ${fmtDate(ticket.first_response_at)}` : sla.response_breached ? 'Dépassée' : `Échéance ${fmtDate(sla.response_due_at)}`}
              </p>
            </div>
            <div>
              <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-500">Résolution</p>
              <p className={cn('mt-0.5 font-medium', (sla.resolution_breached || ticket.is_overdue) && 'text-red-600')}>
                {ticket.resolved_at
                  ? `Résolu le ${fmtDate(ticket.resolved_at)} (${sla.resolution_met ? 'conforme' : 'hors délai'})`
                  : sla.resolution_breached || ticket.is_overdue
                    ? `Dépassée (${fmtDate(sla.resolution_due_at)})`
                    : `Échéance ${fmtDate(sla.resolution_due_at)} · reste ${fmtDuration(sla.remaining_resolution_seconds)}`}
              </p>
              {sla.paused_seconds > 0 && <p className="text-[11px] text-zinc-500">Temps de pause cumulé : {fmtDuration(sla.paused_seconds)}</p>}
            </div>
          </div>
        )}
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        {/* Colonne principale */}
        <div className="space-y-5 lg:col-span-2">
          <div className="card p-5">
            <h2 className="mb-2 text-sm font-semibold">Description</h2>
            <p className="whitespace-pre-line text-sm text-zinc-700 dark:text-zinc-300">{ticket.description}</p>
            {ticket.tags?.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {ticket.tags.map((t: string) => <span key={t} className="rounded-full bg-zinc-100 px-2 py-0.5 text-[11px] text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">#{t}</span>)}
              </div>
            )}
            {ticket.assets_info?.length > 0 && (
              <div className="mt-4 border-t pt-3">
                <p className="mb-1.5 text-xs font-medium text-zinc-500">Actifs concernés</p>
                <div className="flex flex-wrap gap-1.5">
                  {ticket.assets_info.map((a: any) => (
                    <span key={a.id} className="rounded-lg border px-2 py-1 text-xs"><span className="font-mono text-zinc-500">{a.asset_tag}</span> · {a.name}</span>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="card p-5">
            <h2 className="mb-3 flex items-center gap-1.5 text-sm font-semibold"><MessageSquare className="h-4 w-4" /> Conversation ({ticket.comments.length})</h2>
            <div className="space-y-3">
              {ticket.comments.length === 0 && <p className="text-sm text-zinc-500">Aucun commentaire pour le moment.</p>}
              {ticket.comments.map((c: any) => (
                <div key={c.id} className={cn('rounded-xl border p-3.5', c.is_internal ? 'border-amber-200 bg-amber-50/60 dark:border-amber-900 dark:bg-amber-950/30' : 'bg-white dark:bg-zinc-900')}>
                  <div className="mb-1.5 flex flex-wrap items-center gap-2">
                    <Avatar name={c.author?.name} size="sm" />
                    <span className="text-sm font-medium">{c.author?.name}</span>
                    {c.is_internal && <Badge tone="amber"><Lock className="h-3 w-3" /> Note interne</Badge>}
                    <span className="ml-auto text-[11px] text-zinc-400" title={fmtDate(c.created_at)}>{fmtRelative(c.created_at)}</span>
                  </div>
                  <p className="whitespace-pre-line text-sm text-zinc-700 dark:text-zinc-300">{c.body}</p>
                  {c.attachments?.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {c.attachments.map((a: any) => (
                        <button key={a.id} onClick={() => downloadFile(`/attachments/${a.id}/download/`, undefined, a.filename)} className="flex items-center gap-1 rounded-md border bg-white px-2 py-1 text-xs hover:border-brand-300 dark:bg-zinc-900">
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
                <textarea className="input min-h-[90px] resize-y" placeholder={internal ? 'Note interne visible uniquement par les agents…' : 'Écrire un commentaire…'} value={comment} onChange={(e) => setComment(e.target.value)} />
                {commentFiles.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {commentFiles.map((f, i) => (
                      <span key={i} className="flex items-center gap-1 rounded-md border px-2 py-1 text-xs">
                        <Paperclip className="h-3 w-3" /> {f.name}
                        <button type="button" onClick={() => setCommentFiles(commentFiles.filter((_, j) => j !== i))}><XCircle className="h-3 w-3" /></button>
                      </span>
                    ))}
                  </div>
                )}
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-3">
                    {canViewAll && (
                      <label className="flex cursor-pointer items-center gap-1.5 text-xs text-zinc-600 dark:text-zinc-300">
                        <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-amber-600 focus:ring-amber-500" checked={internal} onChange={(e) => setInternal(e.target.checked)} />
                        <Lock className="h-3 w-3" /> Note interne
                      </label>
                    )}
                    {canAttach && (
                      <label className="flex cursor-pointer items-center gap-1.5 text-xs text-zinc-600 hover:text-brand-600 dark:text-zinc-300">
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

          <div className="card p-5">
            <button className="flex w-full items-center justify-between text-sm font-semibold" onClick={() => setShowHistory((v) => !v)}>
              <span className="flex items-center gap-1.5"><History className="h-4 w-4" /> Historique des actions ({ticket.history.length})</span>
              <span className="text-xs text-zinc-400">{showHistory ? 'Masquer' : 'Afficher'}</span>
            </button>
            {showHistory && (
              <ol className="mt-3 space-y-2 border-l pl-4">
                {[...ticket.history].reverse().map((h: any) => (
                  <li key={h.id} className="relative text-xs">
                    <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-brand-400" />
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
          <div className="card p-4">
            <h3 className="mb-3 text-sm font-semibold">Informations</h3>
            <dl className="space-y-2.5 text-sm">
              <div className="flex items-center justify-between gap-2"><dt className="text-zinc-500">Demandeur</dt><dd className="flex items-center gap-1.5 text-right"><Avatar name={ticket.requester?.name} size="sm" /><span className="truncate">{ticket.requester?.name}</span></dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-zinc-500">Agent</dt><dd className="flex items-center gap-1.5 text-right">{ticket.assignee ? <><Avatar name={ticket.assignee.name} size="sm" /><span className="truncate">{ticket.assignee.name}</span></> : <span className="text-zinc-400">Non assigné</span>}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-zinc-500">Équipe</dt><dd>{ticket.team_name || '—'}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-zinc-500">Catégorie</dt><dd className="text-right">{ticket.category_name || '—'}{ticket.subcategory_name ? ` / ${ticket.subcategory_name}` : ''}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-zinc-500">Urgence / Impact</dt><dd>{ticket.urgency} / {ticket.impact}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-zinc-500">Source</dt><dd>{{ portal: 'Portail', agent: 'Agent', ai: 'Assistant IA', email: 'Email' }[ticket.source as string] || ticket.source}</dd></div>
              <div className="flex items-center justify-between gap-2"><dt className="text-zinc-500">Réouvertures</dt><dd>{ticket.reopened_count}</dd></div>
              {ticket.problem && <div className="flex items-center justify-between gap-2"><dt className="text-zinc-500">Problème</dt><dd><Link to="/problemes" className="link">Voir le problème</Link></dd></div>}
            </dl>
            {ticket.attachments?.length > 0 && (
              <div className="mt-4 border-t pt-3">
                <p className="mb-2 text-xs font-medium text-zinc-500">Pièces jointes ({ticket.attachments.length})</p>
                <div className="space-y-1.5">
                  {ticket.attachments.map((a: any) => (
                    <button key={a.id} onClick={() => downloadFile(`/attachments/${a.id}/download/`, undefined, a.filename)} className="flex w-full items-center gap-2 rounded-lg border px-2.5 py-1.5 text-left text-xs transition hover:border-brand-300 hover:bg-brand-50/50 dark:hover:bg-brand-950/30">
                      <Download className="h-3.5 w-3.5 shrink-0 text-zinc-400" />
                      <span className="truncate">{a.filename}</span>
                      <span className="ml-auto shrink-0 text-zinc-400">{(a.size / 1024).toFixed(0)} Ko</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
            {canAttach && (
              <label className="mt-3 flex cursor-pointer items-center justify-center gap-1.5 rounded-lg border border-dashed px-3 py-2 text-xs text-zinc-500 transition hover:border-brand-400 hover:text-brand-600">
                <Paperclip className="h-3.5 w-3.5" /> Ajouter une pièce jointe
                <input type="file" multiple className="hidden" onChange={(e) => { uploadAttachments(e.target.files); e.target.value = '' }} />
              </label>
            )}
          </div>

          {insights && (
            <div className="card p-4">
              <h3 className="mb-2 flex items-center gap-1.5 text-sm font-semibold"><Bot className="h-4 w-4" /> Assistance IA</h3>
              <div className="space-y-3 text-sm">
                <div>
                  <p className="mb-1 text-[11px] font-medium uppercase tracking-wide text-zinc-500">Résumé automatique</p>
                  <p className="text-xs text-zinc-600 dark:text-zinc-300">{insights.summary}</p>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-xs text-zinc-500">Sentiment du demandeur</span>
                  {insights.sentiment.label === 'positive' && <Badge tone="green">Positif</Badge>}
                  {insights.sentiment.label === 'negative' && <Badge tone="red">Négatif</Badge>}
                  {insights.sentiment.label === 'neutral' && <Badge tone="neutral">Neutre</Badge>}
                </div>
                {canViewAll && insights.suggestion && (
                  <div className="rounded-lg border bg-zinc-50 p-2.5 text-xs dark:bg-zinc-800/50">
                    <p className="mb-1 font-medium">Suggestion (à valider)</p>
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
                    <p className="mb-1 text-[11px] font-medium uppercase tracking-wide text-zinc-500">Tickets similaires</p>
                    <ul className="space-y-1">
                      {insights.similar_tickets.map((s: any) => (
                        <li key={s.id}>
                          <Link to={`/tickets/${s.id}`} className="block rounded-md px-1.5 py-1 text-xs hover:bg-zinc-100 dark:hover:bg-zinc-800">
                            <span className="font-mono text-zinc-500">{s.number}</span> · {s.title}
                          </Link>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {insights.suggested_articles?.length > 0 && (
                  <div>
                    <p className="mb-1 text-[11px] font-medium uppercase tracking-wide text-zinc-500">Articles suggérés</p>
                    <ul className="space-y-1">
                      {insights.suggested_articles.map((a: any) => (
                        <li key={a.id}>
                          <Link to={`/connaissances?article=${a.id}`} className="flex items-start gap-1.5 rounded-md px-1.5 py-1 text-xs hover:bg-zinc-100 dark:hover:bg-zinc-800">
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
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Relations</h3>
              <ul className="space-y-1.5 text-xs">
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
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Tickets fusionnés ({ticket.merged_ticket_numbers.length})</h3>
              <p className="text-xs text-zinc-500">{ticket.merged_ticket_numbers.join(', ')}</p>
            </div>
          )}
        </div>
      </div>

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
