import { useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AlertTriangle, ArrowLeft, Bot, Check, FileUp, Lightbulb, Paperclip, Sparkles, Ticket, X } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useAgents, useCategories, useServices, useTeams } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Field, LoadingBlock, PageHeader, PriorityBadge } from '../components/ui'
import { PRIORITY_LABELS, TYPE_LABELS } from '../lib/utils'

export default function TicketNew() {
  const { hasPerm } = useAuth()
  const isAgent = hasPerm('ticket.view_all')
  const navigate = useNavigate()
  const toast = useToast()
  const [sp] = useSearchParams()
  const categories = useCategories()
  const teams = useTeams()
  const agents = useAgents()
  const services = useServices()

  const [type, setType] = useState(sp.get('type') || 'incident')
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [category, setCategory] = useState('')
  const [subcategory, setSubcategory] = useState('')
  const [urgency, setUrgency] = useState('normal')
  const [impact, setImpact] = useState('normal')
  const [priority, setPriority] = useState('')
  const [requesterId, setRequesterId] = useState('')
  const [teamId, setTeamId] = useState('')
  const [assigneeId, setAssigneeId] = useState('')
  const [autoAssign, setAutoAssign] = useState(false)
  const [tags, setTags] = useState('')
  const [files, setFiles] = useState<File[]>([])
  const [suggestion, setSuggestion] = useState<any>(null)
  const [suggesting, setSuggesting] = useState(false)
  const [similar, setSimilar] = useState<any[]>([])
  const [serviceId, setServiceId] = useState('')
  const [serviceData, setServiceData] = useState<Record<string, any>>({})
  const selectedService = (services.data || []).find((s: any) => String(s.id) === serviceId)

  const roots = (categories.data || []).filter((c: any) => !c.parent)
  const children = (categories.data || []).filter((c: any) => String(c.parent) === String(category))

  const requesters = useQuery({
    queryKey: ['requesters-list'],
    queryFn: () => api<any>('/users/requesters/'),
    enabled: isAgent,
  })

  const runSuggest = async () => {
    if (!title.trim() && !description.trim()) {
      toast.toast("Renseignez d'abord un titre ou une description.", 'info')
      return
    }
    setSuggesting(true)
    try {
      const res = await api<any>('/ai/suggest/', { method: 'POST', body: { title, description, category: category || undefined } })
      setSuggestion(res)
      const sim = await api<any>('/ai/similar/', { method: 'POST', body: { title, description } })
      setSimilar(sim.results || [])
    } catch (e) {
      toast.error(e)
    } finally {
      setSuggesting(false)
    }
  }

  const applySuggestion = () => {
    if (!suggestion) return
    if (suggestion.category?.id) {
      const cat = (categories.data || []).find((c: any) => c.id === suggestion.category.id)
      if (cat) {
        if (cat.parent) {
          setCategory(String(cat.parent))
          setSubcategory(String(cat.id))
        } else {
          setCategory(String(cat.id))
          setSubcategory('')
        }
      }
    }
    if (isAgent) {
      if (suggestion.priority) setPriority(suggestion.priority)
      if (suggestion.team?.id) setTeamId(String(suggestion.team.id))
    }
    toast.success('Suggestion appliquée — vérifiez avant de valider.')
  }

  const mutation = useMutation({
    mutationFn: async () => {
      const payload: any = {
        title: title.trim(), description: description.trim(), type,
        category: category ? Number(category) : null,
        subcategory: subcategory ? Number(subcategory) : null,
        urgency, impact,
        tags: tags.split(',').map((t) => t.trim()).filter(Boolean),
      }
      if (serviceId) {
        payload.type = 'request'
        payload.service = Number(serviceId)
        payload.service_data = serviceData
      }
      if (isAgent) {
        if (priority) payload.priority = priority
        if (requesterId) payload.requester_id = Number(requesterId)
        if (teamId) payload.team = Number(teamId)
        if (assigneeId) payload.assignee = Number(assigneeId)
        if (autoAssign) payload.auto_assign = true
      }
      const created = await api<any>('/tickets/', { method: 'POST', body: payload })
      if (files.length > 0) {
        const fd = new FormData()
        files.forEach((f) => fd.append('files', f))
        try {
          await api(`/tickets/${created.id}/attachments/`, { method: 'POST', form: fd })
        } catch (err: any) {
          toast.toast(`Ticket créé, mais l'envoi des pièces jointes a échoué : ${err.message}`, 'error')
        }
      }
      return created
    },
    onSuccess: (created) => {
      toast.success(`Ticket ${created.number} créé.`)
      navigate(`/tickets/${created.id}`)
    },
    onError: (e: any) => toast.error(e),
  })

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    if (title.trim().length < 3) return toast.toast('Le titre doit contenir au moins 3 caractères.', 'error')
    if (description.trim().length < 5) return toast.toast('La description est trop courte.', 'error')
    mutation.mutate()
  }

  const selectedAgentTeams = useMemo(() => {
    if (!assigneeId) return []
    const ag = agents.data?.find((a: any) => String(a.id) === assigneeId)
    return ag ? ag.teams || [] : []
  }, [assigneeId, agents.data])

  return (
    <div>
      <PageHeader
        title="Créer un ticket"
        subtitle={isAgent ? 'Enregistrez un incident, une demande, un problème ou un changement pour un collaborateur.' : 'Décrivez votre besoin, nous vous répondrons rapidement.'}
        actions={<Link to="/mes-tickets" className="btn-secondary btn-sm"><ArrowLeft className="h-3.5 w-3.5" /> Retour</Link>}
      />

      <form onSubmit={submit} className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <div className="card space-y-4 p-5">
            {!isAgent && (
              <div className="grid grid-cols-2 gap-2">
                {(['incident', 'request'] as const).map((t) => (
                  <button
                    type="button"
                    key={t}
                    onClick={() => { setType(t); if (t !== 'request') { setServiceId(''); setServiceData({}) } }}
                    className={`flex items-center gap-2.5 rounded-xl border p-3 text-left transition ${type === t ? 'border-brand-500 bg-brand-50/60 ring-1 ring-brand-500/30 dark:bg-brand-950/40' : 'hover:bg-zinc-50 dark:hover:bg-zinc-800'}`}
                  >
                    {t === 'incident' ? <AlertTriangle className="h-5 w-5 text-red-500" /> : <Ticket className="h-5 w-5 text-sky-500" />}
                    <span>
                      <span className="block text-sm font-medium">{t === 'incident' ? 'Déclarer un incident' : 'Demande de service'}</span>
                      <span className="block text-xs text-zinc-500">{t === 'incident' ? 'Quelque chose ne fonctionne plus' : 'Accès, matériel, logiciel…'}</span>
                    </span>
                  </button>
                ))}
              </div>
            )}
            {isAgent && (
              <Field label="Type de ticket" required>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {Object.entries(TYPE_LABELS).map(([v, l]) => (
                    <button type="button" key={v} onClick={() => { setType(v); if (v !== 'request') { setServiceId(''); setServiceData({}) } }} className={`rounded-lg border px-2 py-2 text-sm font-medium transition ${type === v ? 'border-brand-500 bg-brand-50 text-brand-700 dark:bg-brand-950 dark:text-brand-300' : 'hover:bg-zinc-50 dark:hover:bg-zinc-800'}`}>
                      {l}
                    </button>
                  ))}
                </div>
              </Field>
            )}

            {type === 'request' && (
              <div className="rounded-xl border bg-zinc-50/60 p-3.5 dark:bg-zinc-800/30">
                <Field label="Service du catalogue" hint="Sélectionnez un service pour utiliser son formulaire dédié (modèle de demande).">
                  <select
                    className="input"
                    value={serviceId}
                    onChange={(e) => {
                      const id = e.target.value
                      setServiceId(id)
                      setServiceData({})
                      const svc = (services.data || []).find((x: any) => String(x.id) === id)
                      if (svc && !title.trim()) setTitle(svc.name)
                    }}
                  >
                    <option value="">— Demande libre (sans modèle) —</option>
                    {(services.data || []).filter((s: any) => s.is_active).map((s: any) => (
                      <option key={s.id} value={s.id}>{s.name}{s.category_name ? ` · ${s.category_name}` : ''}</option>
                    ))}
                  </select>
                </Field>
                {selectedService && (
                  <div className="mt-3 space-y-3">
                    {selectedService.description && <p className="text-xs text-zinc-600 dark:text-zinc-300">{selectedService.description}</p>}
                    {selectedService.instructions && <p className="rounded-lg border border-dashed px-3 py-2 text-xs text-zinc-500"><strong>À préparer :</strong> {selectedService.instructions}</p>}
                    {selectedService.requires_approval && <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:bg-amber-950/40 dark:text-amber-300">Cette demande nécessite une validation avant traitement.</p>}
                    {(selectedService.fields || []).map((f: any) => (
                      <Field key={f.key} label={f.label} required={f.required} hint={f.help_text || undefined}>
                        {f.field_type === 'textarea' ? (
                          <textarea className="input min-h-[70px]" value={serviceData[f.key] || ''} onChange={(e) => setServiceData((v) => ({ ...v, [f.key]: e.target.value }))} placeholder={f.placeholder || undefined} required={f.required} />
                        ) : f.field_type === 'select' ? (
                          <select className="input" value={serviceData[f.key] || ''} onChange={(e) => setServiceData((v) => ({ ...v, [f.key]: e.target.value }))} required={f.required}>
                            <option value="">— Sélectionner —</option>
                            {(f.options || []).map((o: string) => <option key={o} value={o}>{o}</option>)}
                          </select>
                        ) : f.field_type === 'checkbox' ? (
                          <label className="flex cursor-pointer items-center gap-2 text-sm">
                            <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600" checked={!!serviceData[f.key]} onChange={(e) => setServiceData((v) => ({ ...v, [f.key]: e.target.checked }))} /> Oui
                          </label>
                        ) : (
                          <input
                            className="input"
                            type={f.field_type === 'number' ? 'number' : f.field_type === 'date' ? 'date' : f.field_type === 'email' ? 'email' : 'text'}
                            value={serviceData[f.key] ?? ''}
                            onChange={(e) => setServiceData((v) => ({ ...v, [f.key]: e.target.value }))}
                            placeholder={f.placeholder || undefined}
                            required={f.required}
                          />
                        )}
                      </Field>
                    ))}
                  </div>
                )}
              </div>
            )}

            <Field label="Titre" required>
              <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Ex. : Impossible de se connecter au VPN" maxLength={240} required />
            </Field>
            <Field label="Description détaillée" required hint="Contexte, message d'erreur, étapes pour reproduire, impact…">
              <textarea className="input min-h-[130px] resize-y" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Décrivez précisément le problème ou la demande…" required />
            </Field>

            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Catégorie">
                <select className="input" value={category} onChange={(e) => { setCategory(e.target.value); setSubcategory('') }}>
                  <option value="">— Sélectionner —</option>
                  {roots.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </Field>
              <Field label="Sous-catégorie">
                <select className="input" value={subcategory} onChange={(e) => setSubcategory(e.target.value)} disabled={children.length === 0}>
                  <option value="">{children.length ? '— Sélectionner —' : 'Choisissez d\'abord une catégorie'}</option>
                  {children.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </Field>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Urgence">
                <select className="input" value={urgency} onChange={(e) => setUrgency(e.target.value)}>
                  <option value="low">Basse</option>
                  <option value="normal">Normale</option>
                  <option value="high">Haute</option>
                </select>
              </Field>
              <Field label="Impact">
                <select className="input" value={impact} onChange={(e) => setImpact(e.target.value)}>
                  <option value="low">Faible (moi uniquement)</option>
                  <option value="normal">Moyen (mon équipe)</option>
                  <option value="high">Élevé (plusieurs équipes / service critique)</option>
                </select>
              </Field>
            </div>

            {isAgent && (
              <>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Priorité" hint="Vide = calculée automatiquement à partir de l'urgence et de l'impact.">
                    <select className="input" value={priority} onChange={(e) => setPriority(e.target.value)}>
                      <option value="">Automatique (urgence × impact)</option>
                      {Object.entries(PRIORITY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                    </select>
                  </Field>
                  <Field label="Demandeur" hint="Vide = vous-même.">
                    <select className="input" value={requesterId} onChange={(e) => setRequesterId(e.target.value)}>
                      <option value="">Moi-même</option>
                      {(requesters.data || []).map((u: any) => <option key={u.id} value={u.id}>{u.name} ({u.email})</option>)}
                    </select>
                  </Field>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Équipe">
                    <select className="input" value={teamId} onChange={(e) => setTeamId(e.target.value)}>
                      <option value="">Auto (équipe de la catégorie)</option>
                      {(teams.data || []).filter((t: any) => t.is_active).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
                    </select>
                  </Field>
                  <Field label="Agent">
                    <select className="input" value={assigneeId} onChange={(e) => setAssigneeId(e.target.value)}>
                      <option value="">Non assigné</option>
                      {(agents.data || []).map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}
                    </select>
                  </Field>
                </div>
                {!assigneeId && (
                  <label className="flex cursor-pointer items-center gap-2 text-sm">
                    <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500" checked={autoAssign} onChange={(e) => setAutoAssign(e.target.checked)} />
                    Affectation automatique à l'agent disponible le moins chargé
                  </label>
                )}
                {selectedAgentTeams.length > 0 && <p className="text-xs text-zinc-500">Équipes de l'agent : {selectedAgentTeams.join(', ')}</p>}
              </>
            )}

            <Field label="Étiquettes" hint="Séparées par des virgules (optionnel).">
              <input className="input" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="vpn, réseau, télétravail" />
            </Field>

            <Field label="Pièces jointes" hint="Images, PDF, documents, logs — 10 Mo max par fichier.">
              <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed px-4 py-5 text-sm text-zinc-500 transition hover:border-brand-400 hover:bg-brand-50/40 dark:hover:bg-brand-950/30">
                <FileUp className="h-4 w-4" /> Cliquez pour joindre des fichiers
                <input
                  type="file"
                  className="hidden"
                  multiple
                  onChange={(e) => setFiles((prev) => [...prev, ...Array.from(e.target.files || [])])}
                />
              </label>
              {files.length > 0 && (
                <ul className="mt-2 space-y-1.5">
                  {files.map((f, i) => (
                    <li key={i} className="flex items-center justify-between gap-2 rounded-lg border px-3 py-1.5 text-xs">
                      <span className="flex min-w-0 items-center gap-1.5"><Paperclip className="h-3.5 w-3.5 shrink-0 text-zinc-400" /><span className="truncate">{f.name}</span><span className="text-zinc-400">({(f.size / 1024).toFixed(0)} Ko)</span></span>
                      <button type="button" className="text-zinc-400 hover:text-red-600" onClick={() => setFiles(files.filter((_, j) => j !== i))}><X className="h-3.5 w-3.5" /></button>
                    </li>
                  ))}
                </ul>
              )}
            </Field>
          </div>

          <div className="flex items-center justify-end gap-2">
            <Link to="/tickets" className="btn-secondary">Annuler</Link>
            <button type="submit" className="btn-primary" disabled={mutation.isPending}>
              {mutation.isPending ? 'Création…' : 'Créer le ticket'}
            </button>
          </div>
        </div>

        <div className="space-y-4">
          <div className="card p-4">
            <div className="mb-2 flex items-center justify-between gap-2">
              <h3 className="flex items-center gap-1.5 text-sm font-semibold"><Bot className="h-4 w-4" /> Assistance IA</h3>
              <button type="button" onClick={runSuggest} disabled={suggesting} className="btn-secondary btn-sm">
                <Sparkles className="h-3.5 w-3.5" /> {suggesting ? 'Analyse…' : 'Analyser'}
              </button>
            </div>
            <p className="text-xs text-zinc-500">
              L'IA propose une catégorie, une priorité et une équipe à partir du texte. <strong>Vous gardez la décision finale.</strong>
            </p>
            {suggestion && (
              <div className="mt-3 space-y-2 rounded-lg border bg-zinc-50/60 p-3 text-sm dark:bg-zinc-800/40">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-zinc-500">Catégorie suggérée</span>
                  <span className="font-medium">{suggestion.category?.name || 'Aucune'}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-xs text-zinc-500">Priorité suggérée</span>
                  <PriorityBadge priority={suggestion.priority} />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-xs text-zinc-500">Équipe suggérée</span>
                  <span className="font-medium">{suggestion.team?.name || '—'}</span>
                </div>
                <p className="text-[11px] text-zinc-400">Confiance : {Math.round((suggestion.confidence || 0) * 100)}% · {suggestion.priority_reason}</p>
                <button type="button" onClick={applySuggestion} className="btn-primary btn-sm w-full"><Check className="h-3.5 w-3.5" /> Appliquer la suggestion</button>
              </div>
            )}
            {similar.length > 0 && (
              <div className="mt-3 border-t pt-3">
                <p className="mb-1.5 text-xs font-medium text-zinc-500">Tickets similaires existants</p>
                <ul className="space-y-1.5">
                  {similar.map((s) => (
                    <li key={s.id}>
                      <Link to={`/tickets/${s.id}`} target="_blank" className="block rounded-md px-2 py-1 text-xs hover:bg-zinc-100 dark:hover:bg-zinc-800">
                        <span className="font-mono text-zinc-500">{s.number}</span> · {s.title}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {!isAgent && (
              <p className="mt-3 rounded-lg bg-brand-50 px-3 py-2 text-[11px] text-brand-800 dark:bg-brand-950/50 dark:text-brand-200">
                <Lightbulb className="mr-1 inline h-3 w-3" /> Astuce : plus votre description est précise, plus votre ticket sera résolu rapidement.
              </p>
            )}
          </div>
          {isAgent && (
            <div className="card p-4 text-xs text-zinc-500">
              <p className="mb-1 font-semibold text-zinc-700 dark:text-zinc-300">Workflow & SLA</p>
              À la création, le SLA applicable est sélectionné selon la priorité et la catégorie. Le temps d'attente en statut « En attente » peut suspendre le compteur si la politique le prévoit.
            </div>
          )}
        </div>
      </form>
    </div>
  )
}
