import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { AlertTriangle, Boxes, GitBranch, MonitorSmartphone, Pencil, Plus, Search, Server, Trash2, UserCheck, Wifi, Wrench, X } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useDepartments, useUsersList } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Badge, ErrorState, Field, LoadingBlock, Modal, PageHeader, StatCard, StatusBadge } from '../components/ui'
import { ASSET_CRITICALITY_LABELS, ASSET_STATUS_LABELS, ASSET_TYPE_LABELS, fmtDate } from '../lib/utils'

const TYPE_ICONS: Record<string, any> = { computer: MonitorSmartphone, printer: Boxes, server: Server, network: Wifi, software: Boxes, other: Boxes }
const STATUS_TONES: Record<string, any> = { in_use: 'green', in_stock: 'blue', maintenance: 'amber', retired: 'neutral', lost: 'red' }
const CRITICALITY_TONES: Record<string, any> = { low: 'neutral', normal: 'blue', high: 'amber', critical: 'red' }
const RELATION_TYPES = [
  { value: 'depends_on', label: 'Dépend de' },
  { value: 'runs_on', label: "S'exécute sur" },
  { value: 'hosted_on', label: 'Hébergé sur' },
  { value: 'connects_to', label: 'Connecté à' },
  { value: 'backed_up_by', label: 'Sauvegardé par' },
]
const HISTORY_LABELS: Record<string, string> = {
  created: 'Création', updated: 'Modification', assigned: 'Affectation', unassigned: 'Désaffectation',
  status_changed: "Changement d'état", relation_added: 'Relation ajoutée', relation_removed: 'Relation supprimée',
}

const emptyForm = {
  name: '', asset_type: 'computer', manufacturer: '', model: '', serial_number: '',
  criticality: 'normal', vendor: '', location: '', department: '', purchase_date: '', warranty_end: '',
  license_key: '', license_seats: '', license_expires: '', notes: '',
}

export default function Assets() {
  const { hasPerm } = useAuth()
  const canManage = hasPerm('asset.manage')
  const canAssignPerm = hasPerm('asset.assign') || canManage
  const toast = useToast()
  const qc = useQueryClient()
  const departments = useDepartments()
  const users = useUsersList()

  const [search, setSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [critFilter, setCritFilter] = useState('')
  const [expiryFilter, setExpiryFilter] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<any>(null)
  const [form, setForm] = useState<any>(emptyForm)
  const [detail, setDetail] = useState<any>(null)
  const [assignOpen, setAssignOpen] = useState(false)
  const [assignUser, setAssignUser] = useState('')
  const [assignNote, setAssignNote] = useState('')
  const [relForm, setRelForm] = useState({ related_asset: '', relation_type: 'depends_on', note: '' })
  const [impact, setImpact] = useState<any>(null)
  const [statusTarget, setStatusTarget] = useState<string | null>(null)
  const [statusNote, setStatusNote] = useState('')

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['assets', search, typeFilter, statusFilter, critFilter, expiryFilter],
    queryFn: () => api<any>('/assets/', {
      params: {
        search: search || undefined,
        asset_type: typeFilter || undefined,
        status: statusFilter || undefined,
        criticality: critFilter || undefined,
        license_expiring: expiryFilter === 'license' ? 1 : undefined,
        warranty_expiring: expiryFilter === 'warranty' ? 1 : undefined,
        page_size: 200,
      },
    }),
  })

  const assetTickets = useQuery({
    queryKey: ['asset-tickets', detail?.id],
    queryFn: () => api<any[]>(`/assets/${detail.id}/tickets/`, { params: { open: 1 } }),
    enabled: !!detail?.id,
  })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['assets'] })
    qc.invalidateQueries({ queryKey: ['asset-tickets'] })
  }

  const refreshDetail = (a: any) => {
    setDetail(a)
    setImpact(null)
    invalidate()
  }

  const save = useMutation({
    mutationFn: () => {
      const body: any = { ...form }
      delete body.status
      if (body.department) body.department = Number(body.department)
      if (body.license_seats === '') body.license_seats = null
      else if (body.license_seats !== null) body.license_seats = Number(body.license_seats)
      ;['purchase_date', 'warranty_end', 'license_expires'].forEach((k) => { if (!body[k]) body[k] = null })
      if (!body.serial_number) body.serial_number = null
      return editing ? api(`/assets/${editing.id}/`, { method: 'PATCH', body }) : api('/assets/', { method: 'POST', body })
    },
    onSuccess: (a: any) => {
      toast.success(editing ? 'Actif mis à jour.' : `Actif ${a.asset_tag} créé.`)
      setModalOpen(false)
      setEditing(null)
      invalidate()
      if (detail && detail.id === a.id) setDetail(a)
    },
    onError: (e: any) => toast.error(e),
  })

  const remove = useMutation({
    mutationFn: (id: number) => api(`/assets/${id}/`, { method: 'DELETE' }),
    onSuccess: () => {
      toast.success('Actif supprimé.')
      setDetail(null)
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const assign = useMutation({
    mutationFn: () => api(`/assets/${detail.id}/assign/`, { method: 'POST', body: { user_id: Number(assignUser), note: assignNote } }),
    onSuccess: (a: any) => {
      toast.success('Actif affecté.')
      setAssignOpen(false)
      setAssignUser('')
      setAssignNote('')
      refreshDetail(a)
    },
    onError: (e: any) => toast.error(e),
  })

  const unassign = useMutation({
    mutationFn: () => api(`/assets/${detail.id}/unassign/`, { method: 'POST' }),
    onSuccess: (a: any) => {
      toast.success('Actif désaffecté (remis en stock).')
      refreshDetail(a)
    },
    onError: (e: any) => toast.error(e),
  })

  const statusMutation = useMutation({
    mutationFn: () => api(`/assets/${detail.id}/status/`, {
      method: 'POST', body: { status: statusTarget, note: statusNote.trim() },
    }),
    onSuccess: (a: any) => {
      toast.success("État de l'actif mis à jour.")
      setStatusTarget(null)
      setStatusNote('')
      refreshDetail(a)
    },
    onError: (e: any) => toast.error(e),
  })

  const addRelation = useMutation({
    mutationFn: () => api(`/assets/${detail.id}/relations/`, {
      method: 'POST',
      body: {
        related_asset: Number(relForm.related_asset),
        relation_type: relForm.relation_type,
        note: relForm.note.trim(),
      },
    }),
    onSuccess: (a: any) => {
      toast.success('Relation CMDB ajoutée.')
      setRelForm({ related_asset: '', relation_type: 'depends_on', note: '' })
      refreshDetail(a)
    },
    onError: (e: any) => toast.error(e),
  })

  const deleteRelation = useMutation({
    mutationFn: (relationId: number) => api(`/assets/${detail.id}/relations/${relationId}/`, { method: 'DELETE' }),
    onSuccess: (a: any) => {
      toast.success('Relation supprimée.')
      refreshDetail(a)
    },
    onError: (e: any) => toast.error(e),
  })

  const impactMutation = useMutation({
    mutationFn: () => api<any>(`/assets/${detail.id}/impact/`),
    onSuccess: (d: any) => setImpact(d),
    onError: (e: any) => toast.error(e),
  })

  const openCreate = () => {
    setEditing(null)
    setForm(emptyForm)
    setModalOpen(true)
  }
  const openEdit = (a: any) => {
    setEditing(a)
    setForm({
      name: a.name, asset_type: a.asset_type, manufacturer: a.manufacturer || '', model: a.model || '',
      serial_number: a.serial_number || '', criticality: a.criticality || 'normal', vendor: a.vendor || '',
      location: a.location || '', department: a.department || '', purchase_date: a.purchase_date || '',
      warranty_end: a.warranty_end || '', license_key: a.license_key || '', license_seats: a.license_seats ?? '',
      license_expires: a.license_expires || '', notes: a.notes || '',
    })
    setModalOpen(true)
    setDetail(null)
  }

  const openDetail = (a: any) => {
    setDetail(a)
    setImpact(null)
    setRelForm({ related_asset: '', relation_type: 'depends_on', note: '' })
  }

  const openStatus = (target: string) => {
    setStatusNote('')
    setStatusTarget(target)
  }

  const assets = data?.results || []
  const countBy = (k: string, v: string) => assets.filter((a: any) => a[k] === v).length
  const expiringLicenses = assets.filter((a: any) => a.license_expiring_soon).length
  const expiringWarranty = assets.filter((a: any) => a.warranty_expiring_soon).length
  const targetLabel = statusTarget ? ASSET_STATUS_LABELS[statusTarget] : ''
  const relationTargets = assets.filter((a: any) => a.id !== detail?.id)

  return (
    <div>
      <PageHeader
        title="Parc informatique"
        subtitle="CMDB : actifs, dépendances, analyse d'impact, cycle de vie et licences logicielles."
        actions={canManage && <button className="btn-primary btn-sm" onClick={openCreate}><Plus className="h-3.5 w-3.5" /> Nouvel actif</button>}
      />

      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <StatCard label="Total actifs" value={assets.length} icon={<Boxes className="h-4 w-4" />} />
        <StatCard label="En service" value={countBy('status', 'in_use')} tone="green" icon={<UserCheck className="h-4 w-4" />} />
        <StatCard label="En stock / maintenance" value={countBy('status', 'in_stock') + countBy('status', 'maintenance')} tone="amber" />
        <StatCard label="Licences < 30j" value={expiringLicenses} tone="red" />
        <StatCard label="Garanties < 30j" value={expiringWarranty} tone="amber" icon={<AlertTriangle className="h-4 w-4" />} />
      </div>

      <div className="mb-4 flex flex-wrap gap-2.5">
        <div className="relative min-w-[220px] flex-1 sm:max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
          <input className="input h-9 pl-9" placeholder="Rechercher (nom, n° série, tag, localisation)…" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <select className="input h-9 w-44" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">Tous les types</option>
          {Object.entries(ASSET_TYPE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <select className="input h-9 w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">Tous les états</option>
          {Object.entries(ASSET_STATUS_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <select className="input h-9 w-36" value={critFilter} onChange={(e) => setCritFilter(e.target.value)}>
          <option value="">Criticité</option>
          {Object.entries(ASSET_CRITICALITY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <select className="input h-9 w-48" value={expiryFilter} onChange={(e) => setExpiryFilter(e.target.value)}>
          <option value="">Toutes échéances</option>
          <option value="license">Licence expirant &lt; 30j</option>
          <option value="warranty">Garantie expirant &lt; 30j</option>
        </select>
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger le parc informatique." onRetry={() => refetch()} />}

      {data && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead><tr><th>Tag</th><th>Actif</th><th>Type</th><th>Criticité</th><th>N° série</th><th>État</th><th>Affecté à</th><th>Localisation</th><th>Garantie / Licence</th></tr></thead>
              <tbody>
                {assets.map((a: any) => {
                  const Icon = TYPE_ICONS[a.asset_type] || Boxes
                  return (
                    <tr key={a.id} className="cursor-pointer" onClick={() => openDetail(a)}>
                      <td className="whitespace-nowrap font-mono text-xs font-medium text-zinc-500">{a.asset_tag}</td>
                      <td>
                        <div className="flex items-center gap-2">
                          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-zinc-100 text-zinc-500 dark:bg-zinc-800"><Icon className="h-4 w-4" /></span>
                          <div>
                            <p className="font-medium">{a.name}</p>
                            <p className="flex items-center gap-1.5 text-xs text-zinc-500">
                              {[a.manufacturer, a.model].filter(Boolean).join(' ')}
                              {a.relation_count > 0 && <span className="inline-flex items-center gap-0.5 text-brand-600"><GitBranch className="h-3 w-3" /> {a.relation_count}</span>}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="text-xs">{a.asset_type_label}</td>
                      <td><Badge tone={CRITICALITY_TONES[a.criticality] || 'neutral'}>{a.criticality_label}</Badge></td>
                      <td className="font-mono text-xs">{a.serial_number || '—'}</td>
                      <td><Badge tone={STATUS_TONES[a.status]}>{a.status_label}</Badge></td>
                      <td className="text-xs">{a.assigned_to?.name || <span className="text-zinc-400">—</span>}</td>
                      <td className="text-xs">{a.location || '—'}</td>
                      <td className="whitespace-nowrap text-xs">
                        {a.warranty_end && <span className={a.warranty_expiring_soon ? 'block font-medium text-amber-600' : 'block'}>Garantie : {fmtDate(a.warranty_end, false)}{a.warranty_expiring_soon ? ' ⚠' : ''}</span>}
                        {a.license_expires && (
                          <span className={a.license_expiring_soon ? 'block font-medium text-red-600' : 'block'}>
                            Licence : {fmtDate(a.license_expires, false)}{a.license_expiring_soon ? ' ⚠' : ''}
                          </span>
                        )}
                        {!a.warranty_end && !a.license_expires && <span className="text-zinc-400">—</span>}
                      </td>
                    </tr>
                  )
                })}
                {assets.length === 0 && <tr><td colSpan={9} className="py-10 text-center text-zinc-500">Aucun actif trouvé.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Modal actif */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Modifier ${editing.asset_tag}` : 'Nouvel actif'}
        size="lg"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setModalOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={form.name.trim().length < 2 || save.isPending} onClick={() => save.mutate()}>Enregistrer</button>
          </>
        }
      >
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Nom de l'actif" required><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Ex. : PC portable Dell Latitude" /></Field>
            <Field label="Type">
              <select className="input" value={form.asset_type} onChange={(e) => setForm({ ...form, asset_type: e.target.value })}>
                {Object.entries(ASSET_TYPE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Field label="Fabricant"><input className="input" value={form.manufacturer} onChange={(e) => setForm({ ...form, manufacturer: e.target.value })} /></Field>
            <Field label="Modèle"><input className="input" value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} /></Field>
            <Field label="N° de série"><input className="input" value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} /></Field>
            <Field label="Criticité">
              <select className="input" value={form.criticality} onChange={(e) => setForm({ ...form, criticality: e.target.value })}>
                {Object.entries(ASSET_CRITICALITY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Fournisseur"><input className="input" value={form.vendor} onChange={(e) => setForm({ ...form, vendor: e.target.value })} placeholder="Ex. : Dell, CDW…" /></Field>
            <Field label="Localisation"><input className="input" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Bâtiment, étage, salle" /></Field>
            <Field label="Département">
              <select className="input" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })}>
                <option value="">—</option>
                {(departments.data || []).map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Date d'achat"><input type="date" className="input" value={form.purchase_date} onChange={(e) => setForm({ ...form, purchase_date: e.target.value })} /></Field>
            <Field label="Fin de garantie"><input type="date" className="input" value={form.warranty_end} onChange={(e) => setForm({ ...form, warranty_end: e.target.value })} /></Field>
          </div>
          {editing && <p className="rounded-lg bg-zinc-50 px-3 py-2 text-xs text-zinc-500 dark:bg-zinc-800/40">L'état de l'actif (cycle de vie) se pilote depuis sa fiche via les actions dédiées.</p>}
          {form.asset_type === 'software' && (
            <div className="rounded-xl border border-dashed p-3">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-zinc-500">Licence logicielle</p>
              <div className="grid gap-3 sm:grid-cols-3">
                <Field label="Clé de licence"><input className="input" value={form.license_key} onChange={(e) => setForm({ ...form, license_key: e.target.value })} /></Field>
                <Field label="Nombre de sièges"><input type="number" min={0} className="input" value={form.license_seats} onChange={(e) => setForm({ ...form, license_seats: e.target.value })} /></Field>
                <Field label="Date d'expiration"><input type="date" className="input" value={form.license_expires} onChange={(e) => setForm({ ...form, license_expires: e.target.value })} /></Field>
              </div>
            </div>
          )}
          <Field label="Notes"><textarea className="input min-h-[60px]" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field>
        </div>
      </Modal>

      {/* Modal détail */}
      <Modal
        open={!!detail}
        onClose={() => setDetail(null)}
        title={detail ? `${detail.asset_tag} — ${detail.name}` : ''}
        size="xl"
        footer={
          detail && (
            <>
              {canManage && <button className="btn-secondary" onClick={() => openEdit(detail)}><Pencil className="h-3.5 w-3.5" /> Modifier</button>}
              {canManage && <button className="btn-ghost text-red-600" onClick={() => { if (confirm(`Supprimer l'actif ${detail.asset_tag} ?`)) remove.mutate(detail.id) }}><Trash2 className="h-3.5 w-3.5" /> Supprimer</button>}
              {canAssignPerm && detail.assigned_to && <button className="btn-secondary" disabled={unassign.isPending} onClick={() => unassign.mutate()}>Désaffecter</button>}
              {canAssignPerm && detail.status !== 'retired' && detail.status !== 'lost' && (
                <button className="btn-primary" onClick={() => { setAssignUser(detail.assigned_to?.id || ''); setAssignNote(''); setAssignOpen(true) }}><UserCheck className="h-3.5 w-3.5" /> {detail.assigned_to ? 'Réaffecter' : 'Affecter'}</button>
              )}
            </>
          )
        }
      >
        {detail && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="brand">{detail.asset_type_label}</Badge>
              <Badge tone={STATUS_TONES[detail.status]}>{detail.status_label}</Badge>
              <Badge tone={CRITICALITY_TONES[detail.criticality] || 'neutral'}>Criticité : {detail.criticality_label}</Badge>
              {detail.license_expiring_soon && <Badge tone="red">Licence expirant sous 30 jours</Badge>}
              {detail.warranty_expiring_soon && <Badge tone="amber">Garantie expirant sous 30 jours</Badge>}
            </div>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5 rounded-xl border p-4 text-sm sm:grid-cols-3">
              {[
                ['Fabricant', detail.manufacturer], ['Modèle', detail.model], ['N° de série', detail.serial_number],
                ['Fournisseur', detail.vendor], ['Localisation', detail.location], ['Département', detail.department_name],
                ['Affecté à', detail.assigned_to?.name], ["Date d'achat", detail.purchase_date], ['Fin de garantie', detail.warranty_end],
                ['Licence', detail.license_expires ? `expire le ${detail.license_expires}` : null],
                ['Sièges', detail.license_seats], ['Clé', detail.license_key],
                ['Retiré le', detail.retired_at ? fmtDate(detail.retired_at) : null],
              ].filter(([, v]) => v !== null && v !== undefined && v !== '').map(([k, v]) => (
                <div key={k as string}><dt className="text-[11px] uppercase tracking-wide text-zinc-500">{k}</dt><dd className="mt-0.5 break-words font-medium">{v as string}</dd></div>
              ))}
            </dl>
            {detail.notes && <p className="rounded-lg bg-zinc-50 p-3 text-sm text-zinc-600 dark:bg-zinc-800/50 dark:text-zinc-300">{detail.notes}</p>}

            {canManage && (
              <div className="rounded-xl border p-4">
                <p className="mb-2 flex items-center gap-1.5 text-sm font-semibold"><Wrench className="h-4 w-4" /> Cycle de vie</p>
                <div className="flex flex-wrap gap-2">
                  {detail.status === 'maintenance' || detail.status === 'in_stock' ? (
                    detail.assigned_to && detail.status === 'maintenance' && (
                      <button className="btn-secondary btn-sm" onClick={() => openStatus('in_use')}>Remettre en service</button>
                    )
                  ) : null}
                  {!['retired', 'lost'].includes(detail.status) && (
                    <>
                      {detail.status !== 'maintenance' && (
                        <button className="btn-secondary btn-sm" onClick={() => openStatus('maintenance')}>Mettre en maintenance</button>
                      )}
                      <button className="btn-secondary btn-sm" onClick={() => openStatus('retired')}>Retirer</button>
                      <button className="btn-secondary btn-sm text-red-600" onClick={() => openStatus('lost')}>Marquer perdu</button>
                    </>
                  )}
                  {['retired', 'lost'].includes(detail.status) && (
                    <button className="btn-primary btn-sm" onClick={() => openStatus('in_stock')}>Remettre en stock</button>
                  )}
                  {detail.status === 'in_use' && (
                    <button className="btn-secondary btn-sm" onClick={() => openStatus('in_stock')}>Retour en stock</button>
                  )}
                </div>
              </div>
            )}

            <div className="rounded-xl border p-4">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <p className="flex items-center gap-1.5 text-sm font-semibold"><GitBranch className="h-4 w-4" /> Dépendances CMDB ({detail.relations?.length || 0})</p>
                <button className="btn-secondary btn-sm" disabled={impactMutation.isPending} onClick={() => impactMutation.mutate()}>
                  <AlertTriangle className="h-3.5 w-3.5" /> {impactMutation.isPending ? 'Analyse…' : "Analyser l'impact"}
                </button>
              </div>
              {detail.relations?.length === 0 && <p className="text-xs text-zinc-500">Aucune relation. Reliez cet actif aux éléments dont il dépend ou qui dépendent de lui.</p>}
              {detail.relations?.length > 0 && (
                <ul className="space-y-2">
                  {detail.relations.map((r: any) => (
                    <li key={`${r.direction}-${r.id}`} className="flex items-start justify-between gap-3 rounded-lg border bg-zinc-50/60 px-3 py-2 text-xs dark:bg-zinc-800/30">
                      <div className="min-w-0">
                        <p className="font-medium text-zinc-700 dark:text-zinc-200">
                          <span className="mr-1.5 rounded bg-white px-1.5 py-0.5 font-mono text-[11px] text-zinc-500 dark:bg-zinc-900">{r.other_asset.asset_tag}</span>
                          {r.description}
                        </p>
                        {r.note && <p className="mt-0.5 text-zinc-500">{r.note}</p>}
                        <p className="mt-0.5 text-[11px] text-zinc-400">{r.direction === 'outgoing' ? 'Relation sortante' : 'Relation entrante'}{r.created_by_name ? ` · ${r.created_by_name}` : ''}</p>
                      </div>
                      {canManage && (
                        <button className="btn-ghost btn-sm !px-1.5 text-red-600" title="Supprimer la relation" disabled={deleteRelation.isPending} onClick={() => deleteRelation.mutate(r.id)}>
                          <X className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              )}

              {canManage && (
                <div className="mt-3 grid gap-2 border-t pt-3 sm:grid-cols-12">
                  <div className="sm:col-span-5">
                    <Field label="Actif cible">
                      <select className="input h-9" value={relForm.related_asset} onChange={(e) => setRelForm({ ...relForm, related_asset: e.target.value })}>
                        <option value="">— Sélectionner —</option>
                        {relationTargets.map((a: any) => <option key={a.id} value={a.id}>{a.asset_tag} · {a.name}</option>)}
                      </select>
                    </Field>
                  </div>
                  <div className="sm:col-span-3">
                    <Field label="Relation">
                      <select className="input h-9" value={relForm.relation_type} onChange={(e) => setRelForm({ ...relForm, relation_type: e.target.value })}>
                        {RELATION_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                      </select>
                    </Field>
                  </div>
                  <div className="sm:col-span-2">
                    <Field label="Note">
                      <input className="input h-9" value={relForm.note} onChange={(e) => setRelForm({ ...relForm, note: e.target.value })} placeholder="Optionnel" />
                    </Field>
                  </div>
                  <div className="flex items-end sm:col-span-2">
                    <button className="btn-primary btn-sm w-full" disabled={!relForm.related_asset || addRelation.isPending} onClick={() => addRelation.mutate()}>
                      <Plus className="h-3.5 w-3.5" /> Relier
                    </button>
                  </div>
                </div>
              )}

              {impact && (
                <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50/60 p-3.5 dark:border-amber-900/50 dark:bg-amber-950/20">
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-amber-800 dark:text-amber-300">
                    Impact si {impact.asset.asset_tag} est indisponible : {impact.impacted_asset_count} actif(s), {impact.open_ticket_count} ticket(s) ouvert(s)
                  </p>
                  {impact.impacted_assets?.length === 0 && <p className="text-xs text-zinc-500">Aucun actif dépendant recensé.</p>}
                  {impact.impacted_assets?.length > 0 && (
                    <ul className="space-y-1.5">
                      {impact.impacted_assets.map((a: any) => (
                        <li key={a.id} className="flex flex-wrap items-center gap-2 rounded-lg bg-white/70 px-2.5 py-1.5 text-xs dark:bg-zinc-900/40">
                          <span className="font-mono text-zinc-500">{a.asset_tag}</span>
                          <span className="font-medium">{a.name}</span>
                          <Badge tone={CRITICALITY_TONES[a.criticality] || 'neutral'}>{ASSET_CRITICALITY_LABELS[a.criticality] || a.criticality}</Badge>
                          <span className="text-zinc-500">via {a.relation_label.toLowerCase()} · profondeur {a.depth}</span>
                          <span className="w-full font-mono text-[11px] text-zinc-400">{a.path.join(' → ')}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  {impact.open_tickets?.length > 0 && (
                    <div className="mt-3">
                      <p className="mb-1.5 text-xs font-semibold text-amber-800 dark:text-amber-300">Tickets ouverts liés au périmètre</p>
                      <ul className="space-y-1">
                        {impact.open_tickets.map((t: any) => (
                          <li key={t.id} className="flex flex-wrap items-center gap-2 text-xs">
                            <Link to={`/tickets/${t.id}`} className="font-mono text-brand-600 hover:underline" onClick={() => setDetail(null)}>{t.number}</Link>
                            <span className="truncate font-medium">{t.title}</span>
                            <StatusBadge status={t.status} />
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div>
              <p className="mb-2 flex items-center gap-2 text-sm font-semibold">
                Tickets ouverts liés ({assetTickets.data?.length ?? detail.open_ticket_count ?? 0})
                <Link to={`/tickets?search=${encodeURIComponent(detail.asset_tag)}`} className="text-xs font-normal text-brand-600 hover:underline">Tous les tickets →</Link>
              </p>
              {assetTickets.data?.length ? (
                <ul className="space-y-1.5">
                  {assetTickets.data.map((t: any) => (
                    <li key={t.id} className="flex flex-wrap items-center gap-2 rounded-lg border px-3 py-2 text-xs">
                      <Link to={`/tickets/${t.id}`} className="font-mono text-brand-600 hover:underline" onClick={() => setDetail(null)}>{t.number}</Link>
                      <span className="font-medium">{t.title}</span>
                      <StatusBadge status={t.status} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-zinc-500">Aucun ticket ouvert lié à cet actif.</p>
              )}
            </div>

            <div>
              <p className="mb-2 text-sm font-semibold">Historique des interventions ({detail.history?.length || 0})</p>
              <ol className="space-y-2 border-l pl-4">
                {(detail.history || []).map((h: any) => (
                  <li key={h.id} className="relative text-xs">
                    <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-brand-400" />
                    <span className="font-medium text-zinc-700 dark:text-zinc-200">{HISTORY_LABELS[h.action] || h.action}</span>
                    <span className="text-zinc-500"> — {h.note}</span>
                    <span className="block text-[11px] text-zinc-400">{h.actor_name} · {fmtDate(h.created_at)}</span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
      </Modal>

      {/* Modal changement d'état */}
      <Modal
        open={!!statusTarget}
        onClose={() => setStatusTarget(null)}
        title={`Changer l'état : ${targetLabel}`}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setStatusTarget(null)}>Annuler</button>
            <button className="btn-primary" disabled={statusMutation.isPending} onClick={() => statusMutation.mutate()}>Confirmer</button>
          </>
        }
      >
        <div className="space-y-3">
          {statusTarget && ['in_stock', 'retired', 'lost'].includes(statusTarget) && detail?.assigned_to && (
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:bg-amber-950/40 dark:text-amber-300">
              L'actif sera automatiquement désaffecté de {detail.assigned_to.name}.
            </p>
          )}
          {statusTarget && ['retired', 'lost'].includes(statusTarget) && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700 dark:bg-red-950/40 dark:text-red-300">
              Le passage en « {targetLabel} » est refusé tant que des tickets ouverts sont liés à cet actif.
            </p>
          )}
          <Field label="Note (optionnel)">
            <textarea className="input min-h-[70px]" value={statusNote} onChange={(e) => setStatusNote(e.target.value)} placeholder="Motif du changement d'état…" />
          </Field>
        </div>
      </Modal>

      <Modal
        open={assignOpen}
        onClose={() => setAssignOpen(false)}
        title={`Affecter ${detail?.asset_tag || ''}`}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setAssignOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={!assignUser || assign.isPending} onClick={() => assign.mutate()}>Affecter</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Collaborateur" required>
            <select className="input" value={assignUser} onChange={(e) => setAssignUser(e.target.value)}>
              <option value="">— Sélectionner —</option>
              {(users.data || []).filter((u: any) => u.is_active).map((u: any) => <option key={u.id} value={u.id}>{u.name} ({u.email})</option>)}
            </select>
          </Field>
          <Field label="Note (optionnel)"><input className="input" value={assignNote} onChange={(e) => setAssignNote(e.target.value)} placeholder="Ex. : remise en main propre" /></Field>
        </div>
      </Modal>
    </div>
  )
}
