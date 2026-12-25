import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, Search, UserX } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useDepartments } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Avatar, Badge, ErrorState, Field, LoadingBlock, Modal, PageHeader, Pagination } from '../components/ui'
import { fmtDate, ROLE_LABELS } from '../lib/utils'

const emptyForm = { email: '', first_name: '', last_name: '', role: 'requester', department: '', phone: '', job_title: '', is_active: true, password: '' }

export default function Users() {
  const { user: me } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const departments = useDepartments()
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [page, setPage] = useState(1)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<any>(null)
  const [form, setForm] = useState<any>(emptyForm)

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['users-admin', search, roleFilter, page],
    queryFn: () => api<any>('/users/', { params: { search: search || undefined, role: roleFilter || undefined, page, page_size: 20, ordering: 'email' } }),
  })

  const invalidate = () => qc.invalidateQueries({ queryKey: ['users-admin'] })

  const save = useMutation({
    mutationFn: () => {
      const body: any = {
        email: form.email.trim().toLowerCase(), first_name: form.first_name, last_name: form.last_name,
        role: form.role, department: form.department ? Number(form.department) : null,
        phone: form.phone, job_title: form.job_title, is_active: form.is_active,
      }
      if (form.password) body.password = form.password
      return editing ? api(`/users/${editing.id}/`, { method: 'PATCH', body }) : api('/users/', { method: 'POST', body })
    },
    onSuccess: () => {
      toast.success(editing ? 'Utilisateur mis à jour.' : 'Utilisateur créé.')
      setModalOpen(false)
      setEditing(null)
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const deactivate = useMutation({
    mutationFn: (id: number) => api(`/users/${id}/`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Utilisateur désactivé.'); invalidate() },
    onError: (e: any) => toast.error(e),
  })

  const openCreate = () => {
    setEditing(null)
    setForm(emptyForm)
    setModalOpen(true)
  }
  const openEdit = (u: any) => {
    setEditing(u)
    setForm({ email: u.email, first_name: u.first_name || '', last_name: u.last_name || '', role: u.role, department: u.department || '', phone: u.phone || '', job_title: u.job_title || '', is_active: u.is_active, password: '' })
    setModalOpen(true)
  }

  const users = data?.results || []

  return (
    <div>
      <PageHeader
        title="Gestion des utilisateurs"
        subtitle="Comptes, rôles RBAC, départements et activation des accès."
        actions={<button className="btn-primary btn-sm" onClick={openCreate}><Plus className="h-3.5 w-3.5" /> Nouvel utilisateur</button>}
      />

      <div className="mb-4 flex flex-wrap gap-2.5">
        <div className="relative min-w-[220px] flex-1 sm:max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
          <input className="input h-9 pl-9" placeholder="Rechercher (email, nom, poste)…" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1) }} />
        </div>
        <select className="input h-9 w-52" value={roleFilter} onChange={(e) => { setRoleFilter(e.target.value); setPage(1) }}>
          <option value="">Tous les rôles</option>
          {Object.entries(ROLE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger les utilisateurs." onRetry={() => refetch()} />}

      {data && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead><tr><th>Utilisateur</th><th>Rôle</th><th>Département</th><th>Statut</th><th>MFA</th><th>Créé le</th><th></th></tr></thead>
              <tbody>
                {users.map((u: any) => (
                  <tr key={u.id} className={!u.is_active ? 'opacity-50' : ''}>
                    <td>
                      <div className="flex items-center gap-2.5">
                        <Avatar name={u.name} />
                        <div><p className="font-medium">{u.name} {u.id === me?.id && <span className="text-xs font-normal text-zinc-400">(vous)</span>}</p><p className="text-xs text-zinc-500">{u.email}{u.job_title ? ` · ${u.job_title}` : ''}</p></div>
                      </div>
                    </td>
                    <td><Badge tone={u.role === 'admin' ? 'red' : u.role === 'requester' ? 'neutral' : u.role === 'auditor' ? 'purple' : 'brand'}>{ROLE_LABELS[u.role] || u.role}</Badge></td>
                    <td className="text-xs">{u.department_name || '—'}</td>
                    <td>{u.is_active ? <Badge tone="green">Actif</Badge> : <Badge tone="neutral">Désactivé</Badge>}</td>
                    <td>{u.mfa_enabled ? <Badge tone="green">Activée</Badge> : <span className="text-xs text-zinc-400">—</span>}</td>
                    <td className="whitespace-nowrap text-xs text-zinc-500">{fmtDate(u.date_joined, false)}</td>
                    <td className="whitespace-nowrap text-right">
                      <button className="btn-ghost btn-sm !px-2" onClick={() => openEdit(u)} title="Modifier"><Pencil className="h-3.5 w-3.5" /></button>
                      {u.is_active && u.id !== me?.id && (
                        <button className="btn-ghost btn-sm !px-2 text-red-600" onClick={() => { if (confirm(`Désactiver le compte ${u.email} ?`)) deactivate.mutate(u.id) }} title="Désactiver"><UserX className="h-3.5 w-3.5" /></button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={20} count={data.count} onChange={setPage} />
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Modifier ${editing.email}` : 'Nouvel utilisateur'}
        size="lg"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setModalOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={!form.email.trim() || (!editing && form.password.length < 8) || save.isPending} onClick={() => save.mutate()}>{editing ? 'Enregistrer' : 'Créer le compte'}</button>
          </>
        }
      >
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Prénom"><input className="input" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></Field>
            <Field label="Nom"><input className="input" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></Field>
          </div>
          <Field label="Email" required><input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="prenom.nom@entreprise.fr" /></Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Rôle" required>
              <select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                {Object.entries(ROLE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
            <Field label="Département">
              <select className="input" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })}>
                <option value="">—</option>
                {(departments.data || []).map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Fonction"><input className="input" value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} /></Field>
            <Field label="Téléphone"><input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
          </div>
          <Field label={editing ? 'Nouveau mot de passe (laisser vide pour conserver)' : 'Mot de passe initial'} required={!editing} hint="8 caractères minimum, non commun, non numérique.">
            <input className="input" type="password" autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </Field>
          {editing && (
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
              Compte actif
            </label>
          )}
        </div>
      </Modal>
    </div>
  )
}
