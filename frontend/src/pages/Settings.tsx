import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { KeyRound, Pencil, Plus, ShieldCheck, Tags, Trash2, Building2 } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useCategories, useDepartments } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Badge, Field, LoadingBlock, Modal, PageHeader, Tabs } from '../components/ui'
import { PRIORITY_LABELS } from '../lib/utils'

export default function Settings() {
  const { user, hasPerm, refreshUser } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const canCategories = hasPerm('category.manage')
  const canOrg = hasPerm('user.manage')

  const tabs = [
    { key: 'profile', label: 'Mon profil' },
    { key: 'security', label: 'Sécurité' },
    ...(canCategories ? [{ key: 'categories', label: 'Catégories de tickets' }] : []),
    ...(canOrg ? [{ key: 'org', label: 'Départements & compétences' }] : []),
  ]
  const [tab, setTab] = useState('profile')

  // Profil
  const [profile, setProfile] = useState({ first_name: user?.first_name || '', last_name: user?.last_name || '', phone: user?.phone || '', job_title: user?.job_title || '' })
  const saveProfile = useMutation({
    mutationFn: () => api('/auth/me/', { method: 'PATCH', body: profile }),
    onSuccess: async () => { await refreshUser(); toast.success('Profil mis à jour.') },
    onError: (e: any) => toast.error(e),
  })

  // Mot de passe
  const [pwd, setPwd] = useState({ current_password: '', new_password: '' })
  const changePwd = useMutation({
    mutationFn: () => api('/auth/change-password/', { method: 'POST', body: pwd }),
    onSuccess: () => { toast.success('Mot de passe modifié.'); setPwd({ current_password: '', new_password: '' }) },
    onError: (e: any) => toast.error(e),
  })

  // MFA
  const [mfaSetup, setMfaSetup] = useState<any>(null)
  const [mfaCode, setMfaCode] = useState('')
  const [mfaDisable, setMfaDisable] = useState({ password: '', code: '' })
  const startMfa = useMutation({
    mutationFn: () => api<any>('/auth/mfa/setup/', { method: 'POST' }),
    onSuccess: (d) => setMfaSetup(d),
    onError: (e: any) => toast.error(e),
  })
  const enableMfa = useMutation({
    mutationFn: () => api('/auth/mfa/enable/', { method: 'POST', body: { code: mfaCode } }),
    onSuccess: async () => { await refreshUser(); toast.success('MFA activée.'); setMfaSetup(null); setMfaCode('') },
    onError: (e: any) => toast.error(e),
  })
  const disableMfa = useMutation({
    mutationFn: () => api('/auth/mfa/disable/', { method: 'POST', body: mfaDisable }),
    onSuccess: async () => { await refreshUser(); toast.success('MFA désactivée.'); setMfaDisable({ password: '', code: '' }) },
    onError: (e: any) => toast.error(e),
  })

  // Catégories
  const categories = useCategories()
  const [catOpen, setCatOpen] = useState(false)
  const [catEdit, setCatEdit] = useState<any>(null)
  const [catForm, setCatForm] = useState<any>({ name: '', description: '', parent: '', default_team: '' })
  const teams = useQuery({ queryKey: ['teams'], queryFn: () => api<any>('/teams/', { params: { page_size: 100 } }) })
  const saveCat = useMutation({
    mutationFn: () => {
      const body = { name: catForm.name.trim(), description: catForm.description, parent: catForm.parent ? Number(catForm.parent) : null, default_team: catForm.default_team ? Number(catForm.default_team) : null }
      return catEdit ? api(`/categories/${catEdit.id}/`, { method: 'PATCH', body }) : api('/categories/', { method: 'POST', body })
    },
    onSuccess: () => { toast.success('Catégorie enregistrée.'); setCatOpen(false); setCatEdit(null); qc.invalidateQueries({ queryKey: ['categories'] }) },
    onError: (e: any) => toast.error(e),
  })
  const deleteCat = useMutation({
    mutationFn: (id: number) => api(`/categories/${id}/`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Catégorie supprimée.'); qc.invalidateQueries({ queryKey: ['categories'] }) },
    onError: (e: any) => toast.error(e),
  })

  // Organisation
  const departments = useDepartments()
  const skills = useQuery({ queryKey: ['skills'], queryFn: () => api<any>('/skills/', { params: { page_size: 100 } }) })
  const [newDept, setNewDept] = useState('')
  const [newSkill, setNewSkill] = useState('')
  const addDept = useMutation({
    mutationFn: () => api('/departments/', { method: 'POST', body: { name: newDept.trim() } }),
    onSuccess: () => { toast.success('Département créé.'); setNewDept(''); qc.invalidateQueries({ queryKey: ['departments'] }) },
    onError: (e: any) => toast.error(e),
  })
  const delDept = useMutation({
    mutationFn: (id: number) => api(`/departments/${id}/`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Département supprimé.'); qc.invalidateQueries({ queryKey: ['departments'] }) },
    onError: (e: any) => toast.error(e),
  })
  const addSkill = useMutation({
    mutationFn: () => api('/skills/', { method: 'POST', body: { name: newSkill.trim() } }),
    onSuccess: () => { toast.success('Compétence créée.'); setNewSkill(''); qc.invalidateQueries({ queryKey: ['skills'] }) },
    onError: (e: any) => toast.error(e),
  })
  const delSkill = useMutation({
    mutationFn: (id: number) => api(`/skills/${id}/`, { method: 'DELETE' }),
    onSuccess: () => { toast.success('Compétence supprimée.'); qc.invalidateQueries({ queryKey: ['skills'] }) },
    onError: (e: any) => toast.error(e),
  })

  const cats = categories.data || []
  const roots = cats.filter((c: any) => !c.parent)

  return (
    <div>
      <PageHeader title="Paramètres" subtitle="Profil, sécurité du compte et configuration générale de la plateforme." />
      <Tabs tabs={tabs} value={tab} onChange={setTab} />

      {tab === 'profile' && (
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="card p-5 lg:col-span-2">
            <h3 className="mb-4 text-sm font-semibold">Informations personnelles</h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Prénom"><input className="input" value={profile.first_name} onChange={(e) => setProfile({ ...profile, first_name: e.target.value })} /></Field>
              <Field label="Nom"><input className="input" value={profile.last_name} onChange={(e) => setProfile({ ...profile, last_name: e.target.value })} /></Field>
              <Field label="Téléphone"><input className="input" value={profile.phone} onChange={(e) => setProfile({ ...profile, phone: e.target.value })} /></Field>
              <Field label="Fonction"><input className="input" value={profile.job_title} onChange={(e) => setProfile({ ...profile, job_title: e.target.value })} /></Field>
            </div>
            <div className="mt-4 flex justify-end">
              <button className="btn-primary btn-sm" disabled={saveProfile.isPending} onClick={() => saveProfile.mutate()}>Enregistrer le profil</button>
            </div>
          </div>
          <div className="card p-5">
            <h3 className="mb-3 text-sm font-semibold">Compte</h3>
            <dl className="space-y-2 text-sm">
              <div><dt className="text-xs text-zinc-500">Email</dt><dd>{user?.email}</dd></div>
              <div><dt className="text-xs text-zinc-500">Département</dt><dd>{user?.department_name || '—'}</dd></div>
              <div><dt className="text-xs text-zinc-500">Rôle</dt><dd><Badge tone="brand">{user?.role}</Badge></dd></div>
            </dl>
          </div>
        </div>
      )}

      {tab === 'security' && (
        <div className="grid gap-5 lg:grid-cols-2">
          <div className="card p-5">
            <h3 className="mb-1 flex items-center gap-1.5 text-sm font-semibold"><KeyRound className="h-4 w-4" /> Changer le mot de passe</h3>
            <p className="mb-3 text-xs text-zinc-500">8 caractères minimum, pas trop simple.</p>
            <div className="space-y-3">
              <Field label="Mot de passe actuel" required><input type="password" className="input" autoComplete="current-password" value={pwd.current_password} onChange={(e) => setPwd({ ...pwd, current_password: e.target.value })} /></Field>
              <Field label="Nouveau mot de passe" required><input type="password" className="input" autoComplete="new-password" value={pwd.new_password} onChange={(e) => setPwd({ ...pwd, new_password: e.target.value })} /></Field>
              <button className="btn-primary btn-sm" disabled={!pwd.current_password || pwd.new_password.length < 8 || changePwd.isPending} onClick={() => changePwd.mutate()}>Modifier le mot de passe</button>
            </div>
          </div>
          <div className="card p-5">
            <h3 className="mb-1 flex items-center gap-1.5 text-sm font-semibold"><ShieldCheck className="h-4 w-4" /> Authentification à deux facteurs (MFA / TOTP)</h3>
            <p className="mb-3 text-xs text-zinc-500">Optionnelle. Ajoute un code à 6 chiffres généré par une application d'authentification à la connexion.</p>
            {!user?.mfa_enabled && !mfaSetup && (
              <button className="btn-secondary btn-sm" onClick={() => startMfa.mutate()} disabled={startMfa.isPending}>Activer la MFA</button>
            )}
            {!user?.mfa_enabled && mfaSetup && (
              <div className="space-y-3">
                <div className="rounded-lg border bg-zinc-50 p-3 text-xs dark:bg-zinc-800/50">
                  <p className="mb-1 font-medium">1. Ajoutez ce compte dans votre application (Google Authenticator, Authy…) :</p>
                  <p className="mb-2 break-all font-mono">Clé secrète : <strong>{mfaSetup.secret}</strong></p>
                  <p className="break-all text-zinc-500">URI : {mfaSetup.otpauth_uri}</p>
                </div>
                <Field label="2. Saisissez le code généré" required>
                  <input className="input w-40 tracking-[0.3em]" inputMode="numeric" maxLength={6} value={mfaCode} onChange={(e) => setMfaCode(e.target.value.replace(/\D/g, ''))} placeholder="000000" />
                </Field>
                <div className="flex gap-2">
                  <button className="btn-primary btn-sm" disabled={mfaCode.length !== 6 || enableMfa.isPending} onClick={() => enableMfa.mutate()}>Confirmer l'activation</button>
                  <button className="btn-ghost btn-sm" onClick={() => { setMfaSetup(null); setMfaCode('') }}>Annuler</button>
                </div>
              </div>
            )}
            {user?.mfa_enabled && (
              <div className="space-y-3">
                <Badge tone="green">MFA activée sur votre compte</Badge>
                <Field label="Mot de passe actuel" required><input type="password" className="input" value={mfaDisable.password} onChange={(e) => setMfaDisable({ ...mfaDisable, password: e.target.value })} /></Field>
                <Field label="Code MFA actuel" required><input className="input w-40 tracking-[0.3em]" inputMode="numeric" maxLength={6} value={mfaDisable.code} onChange={(e) => setMfaDisable({ ...mfaDisable, code: e.target.value.replace(/\D/g, '') })} /></Field>
                <button className="btn-danger btn-sm" disabled={disableMfa.isPending} onClick={() => disableMfa.mutate()}>Désactiver la MFA</button>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'categories' && (
        <div>
          {categories.isLoading && <LoadingBlock />}
          <div className="mb-4 flex justify-end"><button className="btn-primary btn-sm" onClick={() => { setCatEdit(null); setCatForm({ name: '', description: '', parent: '', default_team: '' }); setCatOpen(true) }}><Plus className="h-3.5 w-3.5" /> Nouvelle catégorie</button></div>
          <div className="card overflow-hidden">
            <table className="table-base">
              <thead><tr><th>Catégorie</th><th>Parent</th><th>Équipe par défaut</th><th>Description</th><th></th></tr></thead>
              <tbody>
                {cats.map((c: any) => (
                  <tr key={c.id}>
                    <td className="font-medium">{c.name}</td>
                    <td className="text-xs">{c.parent_name || <span className="text-zinc-400">—</span>}</td>
                    <td className="text-xs">{c.default_team_name || <span className="text-zinc-400">—</span>}</td>
                    <td className="max-w-[280px] truncate text-xs text-zinc-500">{c.description || '—'}</td>
                    <td className="whitespace-nowrap text-right">
                      <button className="btn-ghost btn-sm !px-2" onClick={() => { setCatEdit(c); setCatForm({ name: c.name, description: c.description || '', parent: c.parent || '', default_team: c.default_team || '' }); setCatOpen(true) }}><Pencil className="h-3.5 w-3.5" /></button>
                      <button className="btn-ghost btn-sm !px-2 text-red-600" onClick={() => { if (confirm(`Supprimer la catégorie ${c.name} ?`)) deleteCat.mutate(c.id) }}><Trash2 className="h-3.5 w-3.5" /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'org' && (
        <div className="grid gap-5 lg:grid-cols-2">
          <div className="card p-5">
            <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold"><Building2 className="h-4 w-4" /> Départements</h3>
            <div className="mb-3 flex gap-2">
              <input className="input" placeholder="Nouveau département…" value={newDept} onChange={(e) => setNewDept(e.target.value)} />
              <button className="btn-primary btn-sm" disabled={!newDept.trim() || addDept.isPending} onClick={() => addDept.mutate()}><Plus className="h-3.5 w-3.5" /> Ajouter</button>
            </div>
            <div className="space-y-1.5">
              {(departments.data || []).map((d: any) => (
                <div key={d.id} className="flex items-center justify-between rounded-lg border px-3 py-2 text-sm">
                  {d.name}
                  <button className="text-zinc-400 hover:text-red-600" onClick={() => { if (confirm(`Supprimer le département ${d.name} ?`)) delDept.mutate(d.id) }}><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              ))}
            </div>
          </div>
          <div className="card p-5">
            <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold"><Tags className="h-4 w-4" /> Compétences agents</h3>
            <div className="mb-3 flex gap-2">
              <input className="input" placeholder="Nouvelle compétence…" value={newSkill} onChange={(e) => setNewSkill(e.target.value)} />
              <button className="btn-primary btn-sm" disabled={!newSkill.trim() || addSkill.isPending} onClick={() => addSkill.mutate()}><Plus className="h-3.5 w-3.5" /> Ajouter</button>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {(skills.data?.results || []).map((s: any) => (
                <span key={s.id} className="flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs">
                  {s.name}
                  <button className="text-zinc-400 hover:text-red-600" onClick={() => delSkill.mutate(s.id)}><Trash2 className="h-3 w-3" /></button>
                </span>
              ))}
            </div>
            <p className="mt-3 text-xs text-zinc-500">Les compétences s'affectent aux agents depuis « Utilisateurs » ou l'API.</p>
          </div>
        </div>
      )}

      <Modal
        open={catOpen}
        onClose={() => setCatOpen(false)}
        title={catEdit ? 'Modifier la catégorie' : 'Nouvelle catégorie'}
        footer={
          <>
            <button className="btn-secondary" onClick={() => setCatOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={!catForm.name.trim() || saveCat.isPending} onClick={() => saveCat.mutate()}>Enregistrer</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Nom" required><input className="input" value={catForm.name} onChange={(e) => setCatForm({ ...catForm, name: e.target.value })} /></Field>
          <Field label="Catégorie parente" hint="Laissez vide pour une catégorie principale.">
            <select className="input" value={catForm.parent} onChange={(e) => setCatForm({ ...catForm, parent: e.target.value })}>
              <option value="">— Aucune (catégorie principale) —</option>
              {roots.filter((r: any) => !catEdit || r.id !== catEdit.id).map((r: any) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
          </Field>
          <Field label="Équipe par défaut" hint="Utilisée pour l'affectation automatique.">
            <select className="input" value={catForm.default_team} onChange={(e) => setCatForm({ ...catForm, default_team: e.target.value })}>
              <option value="">— Aucune —</option>
              {(teams.data?.results || []).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </Field>
          <Field label="Description"><input className="input" value={catForm.description} onChange={(e) => setCatForm({ ...catForm, description: e.target.value })} /></Field>
        </div>
      </Modal>
    </div>
  )
}
