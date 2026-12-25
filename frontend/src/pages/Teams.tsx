import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Mail, Pencil, Plus, Trash2, UserMinus, UserPlus, UsersRound } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useAgents, useCategories } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Avatar, Badge, ErrorState, Field, LoadingBlock, Modal, PageHeader } from '../components/ui'

export default function Teams() {
  const { hasPerm } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const canManage = hasPerm('team.manage')
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['teams'],
    queryFn: () => api<any>('/teams/', { params: { page_size: 100 } }),
  })
  const agents = useAgents()
  const categories = useCategories()

  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<any>(null)
  const [form, setForm] = useState({ name: '', description: '', email: '', is_active: true, default_category_ids: [] as number[] })
  const [addMemberFor, setAddMemberFor] = useState<any>(null)
  const [memberId, setMemberId] = useState('')
  const [isLead, setIsLead] = useState(false)

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['teams'] })
    qc.invalidateQueries({ queryKey: ['categories'] })
  }

  const save = useMutation({
    mutationFn: () =>
      editing
        ? api(`/teams/${editing.id}/`, { method: 'PATCH', body: form })
        : api('/teams/', { method: 'POST', body: form }),
    onSuccess: () => {
      toast.success(editing ? 'Équipe mise à jour.' : 'Équipe créée.')
      setModalOpen(false)
      setEditing(null)
      invalidate()
      refetch()
    },
    onError: (e: any) => toast.error(e),
  })

  const addMember = useMutation({
    mutationFn: () => api(`/teams/${addMemberFor.id}/members/`, { method: 'POST', body: { user_id: Number(memberId), is_lead: isLead } }),
    onSuccess: () => {
      toast.success('Membre ajouté à l\'équipe.')
      setMemberId('')
      setIsLead(false)
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const removeMember = useMutation({
    mutationFn: ({ teamId, userId }: any) => api(`/teams/${teamId}/members/${userId}/remove/`, { method: 'POST' }),
    onSuccess: () => {
      toast.success('Membre retiré.')
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const removeTeam = useMutation({
    mutationFn: (id: number) => api(`/teams/${id}/`, { method: 'DELETE' }),
    onSuccess: () => {
      toast.success('Équipe désactivée.')
      invalidate()
      refetch()
    },
    onError: (e: any) => toast.error(e),
  })

  const openCreate = () => {
    setEditing(null)
    setForm({ name: '', description: '', email: '', is_active: true, default_category_ids: [] })
    setModalOpen(true)
  }

  const openEdit = (team: any) => {
    setEditing(team)
    setForm({
      name: team.name, description: team.description || '', email: team.email || '', is_active: team.is_active,
      default_category_ids: (team.default_categories || []).map((c: any) => (typeof c === 'object' ? c.id : c)),
    })
    setModalOpen(true)
  }

  const toggleCat = (id: number) => {
    setForm((f) => ({
      ...f,
      default_category_ids: f.default_category_ids.includes(id) ? f.default_category_ids.filter((x) => x !== id) : [...f.default_category_ids, id],
    }))
  }

  const teams = data?.results || []

  return (
    <div>
      <PageHeader
        title="Équipes de support"
        subtitle="Organisation des équipes, membres et catégories par défaut pour l'affectation automatique."
        actions={canManage && <button className="btn-primary btn-sm" onClick={openCreate}><Plus className="h-3.5 w-3.5" /> Nouvelle équipe</button>}
      />

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger les équipes." onRetry={() => refetch()} />}

      <div className="grid gap-4 md:grid-cols-2">
        {teams.map((team: any) => (
          <div key={team.id} className={`card p-5 ${!team.is_active ? 'opacity-60' : ''}`}>
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-start gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600 dark:bg-brand-950 dark:text-brand-300"><UsersRound className="h-5 w-5" /></span>
                <div>
                  <h3 className="flex items-center gap-2 font-semibold">{team.name} {!team.is_active && <Badge tone="neutral">Inactive</Badge>}</h3>
                  <p className="text-xs text-zinc-500">{team.description || 'Pas de description'}</p>
                  {team.email && <p className="mt-1 flex items-center gap-1 text-xs text-zinc-500"><Mail className="h-3 w-3" /> {team.email}</p>}
                </div>
              </div>
              {canManage && (
                <div className="flex gap-1">
                  <button className="btn-ghost btn-sm !px-2" onClick={() => openEdit(team)} title="Modifier"><Pencil className="h-3.5 w-3.5" /></button>
                  <button className="btn-ghost btn-sm !px-2 text-red-600" onClick={() => { if (confirm(`Désactiver l'équipe ${team.name} ?`)) removeTeam.mutate(team.id) }} title="Désactiver"><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              )}
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2 text-center">
              <div className="rounded-lg bg-zinc-50 py-2 dark:bg-zinc-800/50"><p className="text-lg font-semibold">{team.open_tickets}</p><p className="text-[11px] text-zinc-500">Tickets ouverts</p></div>
              <div className="rounded-lg bg-zinc-50 py-2 dark:bg-zinc-800/50"><p className="text-lg font-semibold">{team.member_count}</p><p className="text-[11px] text-zinc-500">Membres</p></div>
            </div>

            <div className="mt-4">
              <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-zinc-500">Membres</p>
              <div className="space-y-1.5">
                {(team.members || []).map((m: any) => (
                  <div key={m.id} className="flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-sm">
                    <Avatar name={m.user.name} size="sm" />
                    <span className="flex-1 truncate">{m.user.name}</span>
                    {m.is_lead && <Badge tone="brand">Lead</Badge>}
                    {canManage && (
                      <button className="text-zinc-400 hover:text-red-600" title="Retirer" onClick={() => removeMember.mutate({ teamId: team.id, userId: m.user.id })}>
                        <UserMinus className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                ))}
                {(team.members || []).length === 0 && <p className="text-xs text-zinc-400">Aucun membre.</p>}
              </div>
              {canManage && (
                <button className="btn-secondary btn-sm mt-2" onClick={() => { setAddMemberFor(team); setMemberId(''); setIsLead(false) }}>
                  <UserPlus className="h-3.5 w-3.5" /> Ajouter un membre
                </button>
              )}
            </div>

            {(team.default_categories || []).length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1 border-t pt-3">
                {(team.default_categories || []).map((c: any) => <Badge key={c.id} tone="neutral">{c.full_name || c.name}</Badge>)}
              </div>
            )}
          </div>
        ))}
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Modifier ${editing.name}` : 'Nouvelle équipe'}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setModalOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={!form.name.trim() || save.isPending} onClick={() => save.mutate()}>{editing ? 'Enregistrer' : 'Créer'}</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Nom" required>
            <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Ex. : Support N2" />
          </Field>
          <Field label="Description">
            <textarea className="input min-h-[70px]" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </Field>
          <Field label="Email de l'équipe">
            <input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="equipe@entreprise.fr" />
          </Field>
          <Field label="Catégories par défaut" hint="Les tickets de ces catégories sont affectés à cette équipe.">
            <div className="grid max-h-44 grid-cols-2 gap-1 overflow-y-auto rounded-lg border p-2">
              {(categories.data || []).map((c: any) => (
                <label key={c.id} className="flex cursor-pointer items-center gap-2 rounded-md px-1.5 py-1 text-xs hover:bg-zinc-50 dark:hover:bg-zinc-800">
                  <input type="checkbox" className="h-3.5 w-3.5 rounded border-zinc-300 text-brand-600 focus:ring-brand-500" checked={form.default_category_ids.includes(c.id)} onChange={() => toggleCat(c.id)} />
                  <span className="truncate">{c.full_name || c.name}</span>
                </label>
              ))}
            </div>
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
            Équipe active
          </label>
        </div>
      </Modal>

      <Modal
        open={!!addMemberFor}
        onClose={() => setAddMemberFor(null)}
        title={`Ajouter un membre — ${addMemberFor?.name || ''}`}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setAddMemberFor(null)}>Annuler</button>
            <button className="btn-primary" disabled={!memberId || addMember.isPending} onClick={() => addMember.mutate()}>Ajouter</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Agent" required>
            <select className="input" value={memberId} onChange={(e) => setMemberId(e.target.value)}>
              <option value="">— Sélectionner —</option>
              {(agents.data || []).map((a: any) => <option key={a.id} value={a.id}>{a.name} ({a.email})</option>)}
            </select>
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500" checked={isLead} onChange={(e) => setIsLead(e.target.checked)} />
            Responsable d'équipe (lead) — reçoit les notifications de file d'attente
          </label>
        </div>
      </Modal>
    </div>
  )
}
