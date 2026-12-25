import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, Pencil, Plus, Play, Timer, Trash2, X } from 'lucide-react'
import { api } from '../lib/api'
import { useCategories } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Badge, ErrorState, Field, LoadingBlock, Modal, PageHeader, PriorityBadge, Tabs } from '../components/ui'
import { fmtDuration, PRIORITY_LABELS } from '../lib/utils'

const DAYS = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']

export default function Sla() {
  const toast = useToast()
  const qc = useQueryClient()
  const categories = useCategories()
  const [tab, setTab] = useState('policies')

  const policies = useQuery({ queryKey: ['sla-policies'], queryFn: () => api<any>('/sla-policies/', { params: { page_size: 100 } }) })
  const calendars = useQuery({ queryKey: ['calendars'], queryFn: () => api<any>('/calendars/', { params: { page_size: 100 } }) })

  const [policyOpen, setPolicyOpen] = useState(false)
  const [policyEdit, setPolicyEdit] = useState<any>(null)
  const [policyForm, setPolicyForm] = useState<any>({ name: '', priority: '', category: '', response_minutes: 60, resolution_minutes: 480, pause_pending: true, warn_percent: 80, calendar: '', is_active: true })

  const [calOpen, setCalOpen] = useState(false)
  const [calEdit, setCalEdit] = useState<any>(null)
  const [calForm, setCalForm] = useState<any>({ name: '', timezone: 'Europe/Paris', working_days: [0, 1, 2, 3, 4], start_time: '09:00', end_time: '18:00', is_default: false })
  const [holidayFor, setHolidayFor] = useState<any>(null)
  const [holidayDate, setHolidayDate] = useState('')
  const [holidayName, setHolidayName] = useState('')

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['sla-policies'] })
    qc.invalidateQueries({ queryKey: ['calendars'] })
  }

  const savePolicy = useMutation({
    mutationFn: () => {
      const body = {
        name: policyForm.name,
        priority: policyForm.priority || '',
        category: policyForm.category ? Number(policyForm.category) : null,
        response_minutes: Number(policyForm.response_minutes),
        resolution_minutes: Number(policyForm.resolution_minutes),
        pause_statuses: policyForm.pause_pending ? ['pending'] : [],
        warn_percent: Number(policyForm.warn_percent),
        calendar: policyForm.calendar ? Number(policyForm.calendar) : null,
        is_active: policyForm.is_active,
      }
      return policyEdit ? api(`/sla-policies/${policyEdit.id}/`, { method: 'PATCH', body }) : api('/sla-policies/', { method: 'POST', body })
    },
    onSuccess: () => { toast.success('Politique SLA enregistrée.'); setPolicyOpen(false); invalidate() },
    onError: (e: any) => toast.error(e),
  })

  const deletePolicy = useMutation({
    mutationFn: (id: number) => api(`/sla-policies/${id}/`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Politique supprimée.'); invalidate() },
    onError: (e: any) => toast.error(e),
  })

  const saveCalendar = useMutation({
    mutationFn: () => {
      const body = { ...calForm, start_time: `${calForm.start_time}:00`, end_time: `${calForm.end_time}:00` }
      return calEdit ? api(`/calendars/${calEdit.id}/`, { method: 'PATCH', body }) : api('/calendars/', { method: 'POST', body })
    },
    onSuccess: () => { toast.success('Calendrier enregistré.'); setCalOpen(false); invalidate() },
    onError: (e: any) => toast.error(e),
  })

  const deleteCalendar = useMutation({
    mutationFn: (id: number) => api(`/calendars/${id}/`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Calendrier supprimé.'); invalidate() },
    onError: (e: any) => toast.error(e),
  })

  const addHoliday = useMutation({
    mutationFn: () => api(`/calendars/${holidayFor.id}/holidays/`, { method: 'POST', body: { date: holidayDate, name: holidayName } }),
    onSuccess: () => { toast.success('Jour férié ajouté.'); setHolidayDate(''); setHolidayName(''); invalidate() },
    onError: (e: any) => toast.error(e),
  })

  const deleteHoliday = useMutation({
    mutationFn: (id: number) => api(`/holidays/${id}/`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Jour férié supprimé.'); invalidate() },
    onError: (e: any) => toast.error(e),
  })

  const sweep = useMutation({
    mutationFn: () => api<any>('/sla-policies/sweep/', { method: 'POST' }),
    onSuccess: (r) => toast.success(`Balayage SLA terminé : ${r.checked} tickets analysés, ${r.breached} dépassement(s), ${r.alerted} alerte(s).`),
    onError: (e: any) => toast.error(e),
  })

  const openPolicyCreate = () => {
    setPolicyEdit(null)
    setPolicyForm({ name: '', priority: '', category: '', response_minutes: 60, resolution_minutes: 480, pause_pending: true, warn_percent: 80, calendar: calendars.data?.results?.[0]?.id || '', is_active: true })
    setPolicyOpen(true)
  }
  const openPolicyEdit = (p: any) => {
    setPolicyEdit(p)
    setPolicyForm({
      name: p.name, priority: p.priority || '', category: p.category || '',
      response_minutes: p.response_minutes, resolution_minutes: p.resolution_minutes,
      pause_pending: (p.pause_statuses || []).includes('pending'), warn_percent: p.warn_percent,
      calendar: p.calendar || '', is_active: p.is_active,
    })
    setPolicyOpen(true)
  }

  const openCalCreate = () => {
    setCalEdit(null)
    setCalForm({ name: '', timezone: 'Europe/Paris', working_days: [0, 1, 2, 3, 4], start_time: '09:00', end_time: '18:00', is_default: false })
    setCalOpen(true)
  }
  const openCalEdit = (c: any) => {
    setCalEdit(c)
    setCalForm({ name: c.name, timezone: c.timezone, working_days: c.working_days, start_time: String(c.start_time).slice(0, 5), end_time: String(c.end_time).slice(0, 5), is_default: c.is_default })
    setCalOpen(true)
  }
  const toggleDay = (d: number) => {
    setCalForm((f: any) => ({ ...f, working_days: f.working_days.includes(d) ? f.working_days.filter((x: number) => x !== d) : [...f.working_days, d].sort() }))
  }

  const cats = (categories.data || []).filter((c: any) => !c.parent)

  return (
    <div>
      <PageHeader
        title="SLA & engagements de service"
        subtitle="Politiques de délais par priorité et catégorie, calendriers ouvrés, jours fériés et détection des dépassements."
        actions={
          <button className="btn-secondary btn-sm" onClick={() => sweep.mutate()} disabled={sweep.isPending}>
            <Play className="h-3.5 w-3.5" /> {sweep.isPending ? 'Analyse…' : 'Vérifier les SLA maintenant'}
          </button>
        }
      />

      <Tabs tabs={[{ key: 'policies', label: 'Politiques SLA' }, { key: 'calendars', label: 'Calendriers & jours fériés' }]} value={tab} onChange={setTab} />

      {tab === 'policies' && (
        <>
          <div className="mb-4 flex justify-end"><button className="btn-primary btn-sm" onClick={openPolicyCreate}><Plus className="h-3.5 w-3.5" /> Nouvelle politique</button></div>
          {policies.isLoading && <LoadingBlock />}
          {policies.isError && <ErrorState message="Impossible de charger les politiques SLA." onRetry={() => policies.refetch()} />}
          {policies.data && (
            <div className="card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="table-base">
                  <thead><tr><th>Nom</th><th>Priorité</th><th>Catégorie</th><th>Prise en charge</th><th>Résolution</th><th>Pause</th><th>Alerte</th><th>Calendrier</th><th>Actif</th><th></th></tr></thead>
                  <tbody>
                    {(policies.data.results || []).map((p: any) => (
                      <tr key={p.id}>
                        <td className="font-medium">{p.name}</td>
                        <td>{p.priority ? <PriorityBadge priority={p.priority} /> : <span className="text-xs text-zinc-400">Toutes</span>}</td>
                        <td className="text-xs">{p.category_name || <span className="text-zinc-400">Toutes</span>}</td>
                        <td className="whitespace-nowrap text-xs">{fmtDuration(p.response_minutes * 60)}</td>
                        <td className="whitespace-nowrap text-xs">{fmtDuration(p.resolution_minutes * 60)}</td>
                        <td className="text-xs">{(p.pause_statuses || []).includes('pending') ? <Badge tone="amber">En attente</Badge> : <span className="text-zinc-400">Non</span>}</td>
                        <td className="text-xs">{p.warn_percent}%</td>
                        <td className="text-xs">{p.calendar_name || '—'}</td>
                        <td>{p.is_active ? <Badge tone="green">Actif</Badge> : <Badge tone="neutral">Inactif</Badge>}</td>
                        <td className="whitespace-nowrap text-right">
                          <button className="btn-ghost btn-sm !px-2" onClick={() => openPolicyEdit(p)}><Pencil className="h-3.5 w-3.5" /></button>
                          <button className="btn-ghost btn-sm !px-2 text-red-600" onClick={() => { if (confirm(`Supprimer la politique ${p.name} ?`)) deletePolicy.mutate(p.id) }}><Trash2 className="h-3.5 w-3.5" /></button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
          <p className="mt-3 text-xs text-zinc-500">
            Sélection à la création du ticket : la politique la plus spécifique l'emporte (catégorie &gt; priorité &gt; priorité seule &gt; politique par défaut). Les minutes sont décomptées uniquement sur les plages ouvrées du calendrier.
          </p>
        </>
      )}

      {tab === 'calendars' && (
        <>
          <div className="mb-4 flex justify-end"><button className="btn-primary btn-sm" onClick={openCalCreate}><Plus className="h-3.5 w-3.5" /> Nouveau calendrier</button></div>
          {calendars.isLoading && <LoadingBlock />}
          {calendars.data && (
            <div className="grid gap-4 lg:grid-cols-2">
              {(calendars.data.results || []).map((c: any) => (
                <div key={c.id} className="card p-5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-start gap-3">
                      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600 dark:bg-brand-950 dark:text-brand-300"><CalendarDays className="h-5 w-5" /></span>
                      <div>
                        <h3 className="flex items-center gap-2 font-semibold">{c.name} {c.is_default && <Badge tone="brand">Défaut</Badge>}</h3>
                        <p className="text-xs text-zinc-500">{String(c.start_time).slice(0, 5)} – {String(c.end_time).slice(0, 5)} · {c.timezone}</p>
                        <div className="mt-2 flex gap-1">
                          {DAYS.map((d, i) => (
                            <span key={d} className={`flex h-6 w-8 items-center justify-center rounded-md text-[10px] font-medium ${c.working_days.includes(i) ? 'bg-brand-100 text-brand-700 dark:bg-brand-950 dark:text-brand-300' : 'bg-zinc-100 text-zinc-400 dark:bg-zinc-800'}`}>{d}</span>
                          ))}
                        </div>
                      </div>
                    </div>
                    <div className="flex gap-1">
                      <button className="btn-ghost btn-sm !px-2" onClick={() => openCalEdit(c)}><Pencil className="h-3.5 w-3.5" /></button>
                      <button className="btn-ghost btn-sm !px-2 text-red-600" onClick={() => { if (confirm(`Supprimer le calendrier ${c.name} ?`)) deleteCalendar.mutate(c.id) }}><Trash2 className="h-3.5 w-3.5" /></button>
                    </div>
                  </div>
                  <div className="mt-4">
                    <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-zinc-500">Jours fériés ({c.holidays?.length || 0})</p>
                    <div className="mb-2 space-y-1">
                      {(c.holidays || []).map((h: any) => (
                        <div key={h.id} className="flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs">
                          <span className="font-medium">{h.date}</span>
                          <span className="flex-1 truncate text-zinc-500">{h.name || 'Férié'}</span>
                          <button className="text-zinc-400 hover:text-red-600" onClick={() => deleteHoliday.mutate(h.id)}><X className="h-3.5 w-3.5" /></button>
                        </div>
                      ))}
                      {(c.holidays || []).length === 0 && <p className="text-xs text-zinc-400">Aucun jour férié configuré.</p>}
                    </div>
                    <button className="btn-secondary btn-sm" onClick={() => { setHolidayFor(c); setHolidayDate(''); setHolidayName('') }}><Plus className="h-3.5 w-3.5" /> Ajouter un jour férié</button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      <Modal
        open={policyOpen}
        onClose={() => setPolicyOpen(false)}
        title={policyEdit ? 'Modifier la politique SLA' : 'Nouvelle politique SLA'}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setPolicyOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={!policyForm.name.trim() || savePolicy.isPending} onClick={() => savePolicy.mutate()}>Enregistrer</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Nom" required><input className="input" value={policyForm.name} onChange={(e) => setPolicyForm({ ...policyForm, name: e.target.value })} placeholder="Ex. : SLA Haute priorité" /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Priorité ciblée" hint="Vide = toutes les priorités">
              <select className="input" value={policyForm.priority} onChange={(e) => setPolicyForm({ ...policyForm, priority: e.target.value })}>
                <option value="">Toutes</option>
                {Object.entries(PRIORITY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
            <Field label="Catégorie ciblée" hint="Vide = toutes les catégories">
              <select className="input" value={policyForm.category} onChange={(e) => setPolicyForm({ ...policyForm, category: e.target.value })}>
                <option value="">Toutes</option>
                {cats.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Délai de prise en charge (minutes ouvrées)" required>
              <input type="number" min={1} className="input" value={policyForm.response_minutes} onChange={(e) => setPolicyForm({ ...policyForm, response_minutes: e.target.value })} />
            </Field>
            <Field label="Délai de résolution (minutes ouvrées)" required>
              <input type="number" min={1} className="input" value={policyForm.resolution_minutes} onChange={(e) => setPolicyForm({ ...policyForm, resolution_minutes: e.target.value })} />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Calendrier ouvré">
              <select className="input" value={policyForm.calendar} onChange={(e) => setPolicyForm({ ...policyForm, calendar: e.target.value })}>
                <option value="">Calendrier par défaut</option>
                {(calendars.data?.results || []).map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </Field>
            <Field label="Alerte avant échéance (%)">
              <input type="number" min={1} max={100} className="input" value={policyForm.warn_percent} onChange={(e) => setPolicyForm({ ...policyForm, warn_percent: e.target.value })} />
            </Field>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-600" checked={policyForm.pause_pending} onChange={(e) => setPolicyForm({ ...policyForm, pause_pending: e.target.checked })} />
            Suspendre le SLA lorsque le ticket est « En attente »
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-600" checked={policyForm.is_active} onChange={(e) => setPolicyForm({ ...policyForm, is_active: e.target.checked })} />
            Politique active
          </label>
        </div>
      </Modal>

      <Modal
        open={calOpen}
        onClose={() => setCalOpen(false)}
        title={calEdit ? 'Modifier le calendrier' : 'Nouveau calendrier'}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setCalOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={!calForm.name.trim() || saveCalendar.isPending} onClick={() => saveCalendar.mutate()}>Enregistrer</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Nom" required><input className="input" value={calForm.name} onChange={(e) => setCalForm({ ...calForm, name: e.target.value })} placeholder="Ex. : Standard 9h-18h" /></Field>
          <Field label="Jours ouvrés">
            <div className="flex flex-wrap gap-1.5">
              {DAYS.map((d, i) => (
                <button type="button" key={d} onClick={() => toggleDay(i)} className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${calForm.working_days.includes(i) ? 'border-brand-500 bg-brand-50 text-brand-700 dark:bg-brand-950 dark:text-brand-300' : 'text-zinc-500 hover:bg-zinc-50 dark:hover:bg-zinc-800'}`}>{d}</button>
              ))}
            </div>
          </Field>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Début"><input type="time" className="input" value={calForm.start_time} onChange={(e) => setCalForm({ ...calForm, start_time: e.target.value })} /></Field>
            <Field label="Fin"><input type="time" className="input" value={calForm.end_time} onChange={(e) => setCalForm({ ...calForm, end_time: e.target.value })} /></Field>
            <Field label="Fuseau"><input className="input" value={calForm.timezone} onChange={(e) => setCalForm({ ...calForm, timezone: e.target.value })} /></Field>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-600" checked={calForm.is_default} onChange={(e) => setCalForm({ ...calForm, is_default: e.target.checked })} />
            Calendrier par défaut
          </label>
        </div>
      </Modal>

      <Modal
        open={!!holidayFor}
        onClose={() => setHolidayFor(null)}
        title={`Jour férié — ${holidayFor?.name || ''}`}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setHolidayFor(null)}>Fermer</button>
            <button className="btn-primary" disabled={!holidayDate || addHoliday.isPending} onClick={() => addHoliday.mutate()}>Ajouter</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Date" required><input type="date" className="input" value={holidayDate} onChange={(e) => setHolidayDate(e.target.value)} /></Field>
          <Field label="Libellé"><input className="input" value={holidayName} onChange={(e) => setHolidayName(e.target.value)} placeholder="Ex. : Noël" /></Field>
        </div>
      </Modal>
    </div>
  )
}
