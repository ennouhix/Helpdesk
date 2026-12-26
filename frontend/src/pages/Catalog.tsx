import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { LayoutGrid, Pencil, Plus, Trash2, X } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useServiceCategories, useServices, useTeams } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Badge, EmptyState, Field, LoadingBlock, Modal, PageHeader, PriorityBadge } from '../components/ui'
import { PRIORITY_LABELS } from '../lib/utils'

type FieldRow = {
  key: string
  label: string
  field_type: string
  required: boolean
  options: string
  placeholder: string
  help_text: string
  order: number
}

const FIELD_TYPES: { value: string; label: string }[] = [
  { value: 'text', label: 'Texte court' },
  { value: 'textarea', label: 'Texte long' },
  { value: 'select', label: 'Liste déroulante' },
  { value: 'number', label: 'Nombre' },
  { value: 'date', label: 'Date' },
  { value: 'checkbox', label: 'Case à cocher' },
  { value: 'email', label: 'Email' },
]

const emptyService = () => ({
  name: '', category: '', description: '', instructions: '', icon: '',
  is_active: true, is_public: true, requires_approval: false,
  default_team: '', default_category: '', default_priority: 'normal',
  estimated_delivery_days: '', order: 0,
})

const emptyCategory = () => ({ name: '', description: '', icon: '', order: 0, is_active: true })

function slugKey(value: string) {
  return value
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 60)
}

export default function Catalog() {
  const { hasPerm } = useAuth()
  const canManage = hasPerm('catalog.manage')
  const toast = useToast()
  const qc = useQueryClient()
  const services = useServices()
  const categories = useServiceCategories()
  const teams = useTeams()

  const [svcOpen, setSvcOpen] = useState(false)
  const [svcEdit, setSvcEdit] = useState<any>(null)
  const [form, setForm] = useState(emptyService())
  const [fields, setFields] = useState<FieldRow[]>([])

  const [catOpen, setCatOpen] = useState(false)
  const [catEdit, setCatEdit] = useState<any>(null)
  const [catForm, setCatForm] = useState(emptyCategory())

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['services'] })
    qc.invalidateQueries({ queryKey: ['service-categories'] })
  }

  const openService = (svc?: any) => {
    setSvcEdit(svc || null)
    if (svc) {
      setForm({
        name: svc.name || '', category: svc.category ? String(svc.category) : '',
        description: svc.description || '', instructions: svc.instructions || '', icon: svc.icon || '',
        is_active: !!svc.is_active, is_public: !!svc.is_public, requires_approval: !!svc.requires_approval,
        default_team: svc.default_team ? String(svc.default_team) : '',
        default_category: svc.default_category ? String(svc.default_category) : '',
        default_priority: svc.default_priority || 'normal',
        estimated_delivery_days: svc.estimated_delivery_days ?? '', order: svc.order ?? 0,
      })
      setFields((svc.fields || []).map((f: any) => ({
        key: f.key || '', label: f.label || '', field_type: f.field_type || 'text', required: !!f.required,
        options: Array.isArray(f.options) ? f.options.join(', ') : '', placeholder: f.placeholder || '',
        help_text: f.help_text || '', order: f.order ?? 0,
      })))
    } else {
      setForm(emptyService())
      setFields([])
    }
    setSvcOpen(true)
  }

  const saveService = useMutation({
    mutationFn: () => {
      const payload: any = {
        name: form.name.trim(),
        category: form.category ? Number(form.category) : null,
        description: form.description.trim(),
        instructions: form.instructions.trim(),
        icon: form.icon.trim(),
        is_active: form.is_active,
        is_public: form.is_public,
        requires_approval: form.requires_approval,
        default_team: form.default_team ? Number(form.default_team) : null,
        default_category: form.default_category ? Number(form.default_category) : null,
        default_priority: form.default_priority,
        estimated_delivery_days: form.estimated_delivery_days === '' ? null : Number(form.estimated_delivery_days),
        order: Number(form.order) || 0,
        fields: fields.map((f, i) => ({
          key: f.key.trim() || slugKey(f.label),
          label: f.label.trim() || f.key.trim(),
          field_type: f.field_type,
          required: f.required,
          options: f.field_type === 'select' ? f.options.split(',').map((o) => o.trim()).filter(Boolean) : [],
          placeholder: f.placeholder.trim(),
          help_text: f.help_text.trim(),
          order: i,
        })),
      }
      return svcEdit
        ? api(`/catalog/services/${svcEdit.id}/`, { method: 'PATCH', body: payload })
        : api('/catalog/services/', { method: 'POST', body: payload })
    },
    onSuccess: () => {
      toast.success(svcEdit ? 'Service mis à jour.' : 'Service créé dans le catalogue.')
      setSvcOpen(false)
      refresh()
    },
    onError: (e: any) => toast.error(e),
  })

  const deleteService = useMutation({
    mutationFn: (id: number) => api(`/catalog/services/${id}/`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Service supprimé.'); refresh() },
    onError: (e: any) => toast.error(e),
  })

  const openCategory = (cat?: any) => {
    setCatEdit(cat || null)
    setCatForm(cat ? {
      name: cat.name || '', description: cat.description || '', icon: cat.icon || '',
      order: cat.order ?? 0, is_active: !!cat.is_active,
    } : emptyCategory())
    setCatOpen(true)
  }

  const saveCategory = useMutation({
    mutationFn: () => {
      const payload = {
        name: catForm.name.trim(),
        description: catForm.description.trim(),
        icon: catForm.icon.trim(),
        order: Number(catForm.order) || 0,
        is_active: catForm.is_active,
      }
      return catEdit
        ? api(`/catalog/categories/${catEdit.id}/`, { method: 'PATCH', body: payload })
        : api('/catalog/categories/', { method: 'POST', body: payload })
    },
    onSuccess: () => {
      toast.success(catEdit ? 'Catégorie mise à jour.' : 'Catégorie créée.')
      setCatOpen(false)
      refresh()
    },
    onError: (e: any) => toast.error(e),
  })

  const deleteCategory = useMutation({
    mutationFn: (id: number) => api(`/catalog/categories/${id}/`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Catégorie supprimée.'); refresh() },
    onError: (e: any) => toast.error(e),
  })

  const addField = () => setFields((prev) => [...prev, {
    key: '', label: '', field_type: 'text', required: false, options: '', placeholder: '', help_text: '', order: prev.length,
  }])

  const updateField = (index: number, patch: Partial<FieldRow>) => {
    setFields((prev) => prev.map((f, i) => {
      if (i !== index) return f
      const next = { ...f, ...patch }
      if (patch.label !== undefined && !next.key) next.key = slugKey(patch.label)
      return next
    }))
  }

  const serviceList = services.data || []
  const categoryList = categories.data || []

  return (
    <div>
      <PageHeader
        title="Catalogue de services"
        subtitle="Définissez les services proposés aux collaborateurs, leurs formulaires dynamiques et leur circuit de validation."
        actions={canManage ? (
          <>
            <button className="btn-secondary btn-sm" onClick={() => openCategory()}><Plus className="h-3.5 w-3.5" /> Nouvelle catégorie</button>
            <button className="btn-primary btn-sm" onClick={() => openService()}><Plus className="h-3.5 w-3.5" /> Nouveau service</button>
          </>
        ) : undefined}
      />

      {categories.isLoading && <LoadingBlock />}
      {!categories.isLoading && categoryList.length === 0 && serviceList.length === 0 && (
        <div className="card">
          <EmptyState
            icon={<LayoutGrid className="h-5 w-5" />}
            title="Aucun service au catalogue"
            description={canManage ? 'Créez une première catégorie puis un service pour alimenter le portail des demandes.' : 'Le catalogue sera bientôt disponible.'}
            action={canManage ? <button className="btn-primary btn-sm" onClick={() => openCategory()}><Plus className="h-3.5 w-3.5" /> Nouvelle catégorie</button> : undefined}
          />
        </div>
      )}

      {categoryList.length > 0 && (
        <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {categoryList.map((cat: any) => (
            <div key={cat.id} className="card flex items-start justify-between gap-3 p-4">
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-2 text-sm font-semibold">
                  {cat.name}
                  {!cat.is_active && <Badge tone="neutral">Inactive</Badge>}
                </p>
                {cat.description && <p className="mt-1 line-clamp-2 text-xs text-zinc-500">{cat.description}</p>}
                <p className="mt-1.5 text-[11px] text-zinc-400">{cat.service_count} service{cat.service_count > 1 ? 's' : ''}</p>
              </div>
              {canManage && (
                <div className="flex shrink-0 gap-1">
                  <button className="btn-ghost btn-sm !px-2" onClick={() => openCategory(cat)} title="Modifier"><Pencil className="h-3.5 w-3.5" /></button>
                  <button className="btn-ghost btn-sm !px-2 text-red-600" onClick={() => { if (confirm(`Supprimer la catégorie ${cat.name} ?`)) deleteCategory.mutate(cat.id) }} title="Supprimer"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="card overflow-hidden">
        <div className="flex items-center justify-between border-b px-4 py-3">
          <h2 className="text-sm font-semibold">Services ({serviceList.length})</h2>
        </div>
        {services.isLoading && <LoadingBlock />}
        {!services.isLoading && serviceList.length === 0 && (
          <p className="px-4 py-8 text-center text-sm text-zinc-500">Aucun service configuré.</p>
        )}
        {serviceList.length > 0 && (
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Catégorie</th>
                  <th>Équipe / priorité</th>
                  <th>Formulaire</th>
                  <th>Validation</th>
                  <th>Visibilité</th>
                  {canManage && <th />}
                </tr>
              </thead>
              <tbody>
                {serviceList.map((svc: any) => (
                  <tr key={svc.id}>
                    <td>
                      <p className="font-medium">{svc.name}</p>
                      <p className="max-w-[320px] truncate text-xs text-zinc-500">{svc.description || svc.slug}</p>
                    </td>
                    <td className="text-xs text-zinc-500">{svc.category_name || '—'}</td>
                    <td className="text-xs text-zinc-500">
                      <span className="block">{svc.default_team_name || 'Auto'}</span>
                      <PriorityBadge priority={svc.default_priority} />
                    </td>
                    <td className="text-xs text-zinc-500">{svc.fields?.length || 0} champ{(svc.fields?.length || 0) > 1 ? 's' : ''}</td>
                    <td>{svc.requires_approval ? <Badge tone="amber">Approbation requise</Badge> : <Badge tone="green">Automatique</Badge>}</td>
                    <td>
                      <div className="flex flex-wrap gap-1">
                        {svc.is_active ? <Badge tone="green">Actif</Badge> : <Badge tone="neutral">Inactif</Badge>}
                        {svc.is_public ? <Badge tone="blue">Portail</Badge> : <Badge tone="neutral">Interne</Badge>}
                      </div>
                    </td>
                    {canManage && (
                      <td>
                        <div className="flex justify-end gap-1">
                          <button className="btn-ghost btn-sm !px-2" onClick={() => openService(svc)} title="Modifier"><Pencil className="h-3.5 w-3.5" /></button>
                          <button className="btn-ghost btn-sm !px-2 text-red-600" onClick={() => { if (confirm(`Supprimer le service ${svc.name} ?`)) deleteService.mutate(svc.id) }} title="Supprimer"><Trash2 className="h-3.5 w-3.5" /></button>
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modal service */}
      <Modal
        open={svcOpen}
        onClose={() => setSvcOpen(false)}
        title={svcEdit ? 'Modifier le service' : 'Nouveau service'}
        size="xl"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setSvcOpen(false)}>Annuler</button>
            <button className="btn-primary" onClick={() => saveService.mutate()} disabled={!form.name.trim() || saveService.isPending}>
              {saveService.isPending ? 'Enregistrement…' : 'Enregistrer le service'}
            </button>
          </>
        }
      >
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Nom du service" required>
              <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Ex. : Demande d'accès VPN" />
            </Field>
            <Field label="Catégorie du catalogue">
              <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option value="">— Aucune —</option>
                {categoryList.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </Field>
          </div>
          <Field label="Description">
            <textarea className="input min-h-[70px]" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Ce que couvre le service, à qui il s'adresse…" />
          </Field>
          <Field label="Instructions pour le demandeur" hint="Affichées dans le formulaire de demande sur le portail.">
            <textarea className="input min-h-[60px]" value={form.instructions} onChange={(e) => setForm({ ...form, instructions: e.target.value })} placeholder="Préparez votre numéro de poste, le nom du logiciel…" />
          </Field>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Équipe par défaut">
              <select className="input" value={form.default_team} onChange={(e) => setForm({ ...form, default_team: e.target.value })}>
                <option value="">— Aucune —</option>
                {(teams.data || []).filter((t: any) => t.is_active).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>
            </Field>
            <Field label="Priorité par défaut">
              <select className="input" value={form.default_priority} onChange={(e) => setForm({ ...form, default_priority: e.target.value })}>
                {Object.entries(PRIORITY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
            <Field label="Délai indicatif (jours)">
              <input type="number" min={0} className="input" value={form.estimated_delivery_days} onChange={(e) => setForm({ ...form, estimated_delivery_days: e.target.value })} placeholder="Ex. : 3" />
            </Field>
          </div>
          <div className="flex flex-wrap gap-4">
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} /> Service actif
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600" checked={form.is_public} onChange={(e) => setForm({ ...form, is_public: e.target.checked })} /> Visible sur le portail demandeur
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600" checked={form.requires_approval} onChange={(e) => setForm({ ...form, requires_approval: e.target.checked })} /> Validation requise avant traitement
            </label>
          </div>

          <div className="border-t pt-4">
            <div className="mb-2 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold">Formulaire dynamique</h3>
                <p className="text-xs text-zinc-500">Champs demandés au collaborateur lors de la demande.</p>
              </div>
              <button type="button" className="btn-secondary btn-sm" onClick={addField}><Plus className="h-3.5 w-3.5" /> Ajouter un champ</button>
            </div>
            {fields.length === 0 && <p className="rounded-xl border border-dashed px-4 py-5 text-center text-xs text-zinc-500">Aucun champ spécifique. La demande contiendra uniquement le titre et la description.</p>}
            <div className="space-y-3">
              {fields.map((f, i) => (
                <div key={i} className="rounded-xl border bg-zinc-50/50 p-3 dark:bg-zinc-800/30">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-semibold text-zinc-500">Champ #{i + 1}</span>
                    <button type="button" className="btn-ghost btn-sm !px-2 text-red-600" onClick={() => setFields((prev) => prev.filter((_, j) => j !== i))}><X className="h-3.5 w-3.5" /></button>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-4">
                    <Field label="Libellé" required>
                      <input className="input h-9" value={f.label} onChange={(e) => updateField(i, { label: e.target.value })} placeholder="Ex. : Nom du logiciel" />
                    </Field>
                    <Field label="Clé technique">
                      <input className="input h-9 font-mono text-xs" value={f.key} onChange={(e) => updateField(i, { key: slugKey(e.target.value) })} placeholder="logiciel" />
                    </Field>
                    <Field label="Type">
                      <select className="input h-9" value={f.field_type} onChange={(e) => updateField(i, { field_type: e.target.value })}>
                        {FIELD_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                      </select>
                    </Field>
                    <Field label="Placeholder">
                      <input className="input h-9" value={f.placeholder} onChange={(e) => updateField(i, { placeholder: e.target.value })} />
                    </Field>
                    {f.field_type === 'select' && (
                      <div className="sm:col-span-2">
                        <Field label="Options (séparées par des virgules)" required>
                          <input className="input h-9" value={f.options} onChange={(e) => updateField(i, { options: e.target.value })} placeholder="Option A, Option B" />
                        </Field>
                      </div>
                    )}
                    <div className={f.field_type === 'select' ? 'sm:col-span-1' : 'sm:col-span-2'}>
                      <Field label="Aide">
                        <input className="input h-9" value={f.help_text} onChange={(e) => updateField(i, { help_text: e.target.value })} />
                      </Field>
                    </div>
                    <label className="flex items-center gap-2 self-end pb-1 text-sm">
                      <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600" checked={f.required} onChange={(e) => updateField(i, { required: e.target.checked })} /> Obligatoire
                    </label>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </Modal>

      {/* Modal catégorie */}
      <Modal
        open={catOpen}
        onClose={() => setCatOpen(false)}
        title={catEdit ? 'Modifier la catégorie' : 'Nouvelle catégorie de service'}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setCatOpen(false)}>Annuler</button>
            <button className="btn-primary" onClick={() => saveCategory.mutate()} disabled={!catForm.name.trim() || saveCategory.isPending}>Enregistrer</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Nom" required>
            <input className="input" value={catForm.name} onChange={(e) => setCatForm({ ...catForm, name: e.target.value })} placeholder="Ex. : Accès & comptes" />
          </Field>
          <Field label="Description">
            <textarea className="input min-h-[70px]" value={catForm.description} onChange={(e) => setCatForm({ ...catForm, description: e.target.value })} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Ordre d'affichage">
              <input type="number" min={0} className="input" value={catForm.order} onChange={(e) => setCatForm({ ...catForm, order: Number(e.target.value) })} />
            </Field>
            <label className="flex items-center gap-2 self-end pb-2 text-sm">
              <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600" checked={catForm.is_active} onChange={(e) => setCatForm({ ...catForm, is_active: e.target.checked })} /> Catégorie active
            </label>
          </div>
        </div>
      </Modal>
    </div>
  )
}
