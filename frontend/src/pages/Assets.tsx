import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Boxes, MonitorSmartphone, Pencil, Plus, Search, Server, Trash2, UserCheck, Wifi } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useDepartments, useUsersList } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Badge, ErrorState, Field, LoadingBlock, Modal, PageHeader, StatCard, StatusBadge } from '../components/ui'
import { ASSET_STATUS_LABELS, ASSET_TYPE_LABELS, fmtDate } from '../lib/utils'

const TYPE_ICONS: Record<string, any> = { computer: MonitorSmartphone, printer: Boxes, server: Server, network: Wifi, software: Boxes, other: Boxes }
const STATUS_TONES: Record<string, any> = { in_use: 'green', in_stock: 'blue', maintenance: 'amber', retired: 'neutral', lost: 'red' }

const emptyForm = {
  name: '', asset_type: 'computer', manufacturer: '', model: '', serial_number: '', status: 'in_stock',
  location: '', department: '', purchase_date: '', warranty_end: '', license_key: '', license_seats: '',
  license_expires: '', notes: '',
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
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<any>(null)
  const [form, setForm] = useState<any>(emptyForm)
  const [detail, setDetail] = useState<any>(null)
  const [assignOpen, setAssignOpen] = useState(false)
  const [assignUser, setAssignUser] = useState('')
  const [assignNote, setAssignNote] = useState('')

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['assets', search, typeFilter, statusFilter],
    queryFn: () => api<any>('/assets/', { params: { search: search || undefined, asset_type: typeFilter || undefined, status: statusFilter || undefined, page_size: 200 } }),
  })

  const invalidate = () => qc.invalidateQueries({ queryKey: ['assets'] })

  const save = useMutation({
    mutationFn: () => {
      const body: any = { ...form }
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
      if (detail) api(`/assets/${a.id}/`).then(setDetail).catch(() => {})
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
      setDetail(a)
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const unassign = useMutation({
    mutationFn: () => api(`/assets/${detail.id}/unassign/`, { method: 'POST' }),
    onSuccess: (a: any) => {
      toast.success('Actif désaffecté (remis en stock).')
      setDetail(a)
      invalidate()
    },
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
      serial_number: a.serial_number || '', status: a.status, location: a.location || '',
      department: a.department || '', purchase_date: a.purchase_date || '', warranty_end: a.warranty_end || '',
      license_key: a.license_key || '', license_seats: a.license_seats ?? '', license_expires: a.license_expires || '', notes: a.notes || '',
    })
    setModalOpen(true)
    setDetail(null)
  }

  const assets = data?.results || []
  const countBy = (k: string, v: string) => assets.filter((a: any) => a[k] === v).length
  const expiring = assets.filter((a: any) => a.license_expiring_soon).length

  return (
    <div>
      <PageHeader
        title="Parc informatique"
        subtitle="Ordinateurs, imprimantes, serveurs, équipements réseau et licences logicielles."
        actions={canManage && <button className="btn-primary btn-sm" onClick={openCreate}><Plus className="h-3.5 w-3.5" /> Nouvel actif</button>}
      />

      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Total actifs" value={assets.length} icon={<Boxes className="h-4 w-4" />} />
        <StatCard label="En service" value={countBy('status', 'in_use')} tone="green" icon={<UserCheck className="h-4 w-4" />} />
        <StatCard label="En stock / maintenance" value={countBy('status', 'in_stock') + countBy('status', 'maintenance')} tone="amber" />
        <StatCard label="Licences expirant < 30j" value={expiring} tone="red" />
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
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger le parc informatique." onRetry={() => refetch()} />}

      {data && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead><tr><th>Tag</th><th>Actif</th><th>Type</th><th>N° série</th><th>État</th><th>Affecté à</th><th>Localisation</th><th>Garantie / Licence</th></tr></thead>
              <tbody>
                {assets.map((a: any) => {
                  const Icon = TYPE_ICONS[a.asset_type] || Boxes
                  return (
                    <tr key={a.id} className="cursor-pointer" onClick={() => setDetail(a)}>
                      <td className="whitespace-nowrap font-mono text-xs font-medium text-zinc-500">{a.asset_tag}</td>
                      <td>
                        <div className="flex items-center gap-2">
                          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-zinc-100 text-zinc-500 dark:bg-zinc-800"><Icon className="h-4 w-4" /></span>
                          <div><p className="font-medium">{a.name}</p><p className="text-xs text-zinc-500">{[a.manufacturer, a.model].filter(Boolean).join(' ')}</p></div>
                        </div>
                      </td>
                      <td className="text-xs">{a.asset_type_label}</td>
                      <td className="font-mono text-xs">{a.serial_number || '—'}</td>
                      <td><Badge tone={STATUS_TONES[a.status]}>{a.status_label}</Badge></td>
                      <td className="text-xs">{a.assigned_to?.name || <span className="text-zinc-400">—</span>}</td>
                      <td className="text-xs">{a.location || '—'}</td>
                      <td className="whitespace-nowrap text-xs">
                        {a.warranty_end && <span>Garantie : {fmtDate(a.warranty_end, false)}</span>}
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
                {assets.length === 0 && <tr><td colSpan={8} className="py-10 text-center text-zinc-500">Aucun actif trouvé.</td></tr>}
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
            <Field label="État">
              <select className="input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                {Object.entries(ASSET_STATUS_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Localisation"><input className="input" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Bâtiment, étage, salle" /></Field>
            <Field label="Département">
              <select className="input" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })}>
                <option value="">—</option>
                {(departments.data || []).map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </Field>
            <Field label="Date d'achat"><input type="date" className="input" value={form.purchase_date} onChange={(e) => setForm({ ...form, purchase_date: e.target.value })} /></Field>
          </div>
          <Field label="Fin de garantie"><input type="date" className="input w-full sm:w-1/2" value={form.warranty_end} onChange={(e) => setForm({ ...form, warranty_end: e.target.value })} /></Field>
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
        size="lg"
        footer={
          detail && (
            <>
              {canManage && <button className="btn-secondary" onClick={() => openEdit(detail)}><Pencil className="h-3.5 w-3.5" /> Modifier</button>}
              {canManage && <button className="btn-ghost text-red-600" onClick={() => { if (confirm(`Supprimer l'actif ${detail.asset_tag} ?`)) remove.mutate(detail.id) }}><Trash2 className="h-3.5 w-3.5" /> Supprimer</button>}
              {canAssignPerm && detail.assigned_to && <button className="btn-secondary" disabled={unassign.isPending} onClick={() => unassign.mutate()}>Désaffecter</button>}
              {canAssignPerm && <button className="btn-primary" onClick={() => { setAssignUser(detail.assigned_to?.id || ''); setAssignNote(''); setAssignOpen(true) }}><UserCheck className="h-3.5 w-3.5" /> {detail.assigned_to ? 'Réaffecter' : 'Affecter'}</button>}
            </>
          )
        }
      >
        {detail && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="brand">{detail.asset_type_label}</Badge>
              <Badge tone={STATUS_TONES[detail.status]}>{detail.status_label}</Badge>
              {detail.license_expiring_soon && <Badge tone="red">Licence expirant sous 30 jours</Badge>}
            </div>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5 rounded-xl border p-4 text-sm sm:grid-cols-3">
              {[
                ['Fabricant', detail.manufacturer], ['Modèle', detail.model], ['N° de série', detail.serial_number],
                ['Localisation', detail.location], ['Département', detail.department_name], ["Affecté à", detail.assigned_to?.name],
                ["Date d'achat", detail.purchase_date], ['Fin de garantie', detail.warranty_end],
                ['Licence', detail.license_expires ? `expire le ${detail.license_expires}` : null],
                ['Sièges', detail.license_seats], ['Clé', detail.license_key],
              ].filter(([, v]) => v !== null && v !== undefined && v !== '').map(([k, v]) => (
                <div key={k as string}><dt className="text-[11px] uppercase tracking-wide text-zinc-500">{k}</dt><dd className="mt-0.5 break-words font-medium">{v as string}</dd></div>
              ))}
            </dl>
            {detail.notes && <p className="rounded-lg bg-zinc-50 p-3 text-sm text-zinc-600 dark:bg-zinc-800/50 dark:text-zinc-300">{detail.notes}</p>}

            <div>
              <p className="mb-2 text-sm font-semibold">Tickets liés ({detail.ticket_count})</p>
              <Link to={`/tickets?search=${encodeURIComponent(detail.asset_tag)}`} className="text-xs text-brand-600 hover:underline">Voir les tickets mentionnant cet actif →</Link>
            </div>

            <div>
              <p className="mb-2 text-sm font-semibold">Historique des interventions ({detail.history?.length || 0})</p>
              <ol className="space-y-2 border-l pl-4">
                {(detail.history || []).map((h: any) => (
                  <li key={h.id} className="relative text-xs">
                    <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-brand-400" />
                    <span className="font-medium text-zinc-700 dark:text-zinc-200">{{ created: 'Création', updated: 'Modification', assigned: 'Affectation', unassigned: 'Désaffectation' }[h.action as string] || h.action}</span>
                    <span className="text-zinc-500"> — {h.note}</span>
                    <span className="block text-[11px] text-zinc-400">{h.actor_name} · {fmtDate(h.created_at)}</span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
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
