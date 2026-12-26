import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Bell, KeyRound, Pencil, Plus, ShieldCheck, Tags, Trash2, Building2, Mail, Copy, RefreshCw, Plug } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useCategories, useDepartments } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { Badge, Field, LoadingBlock, Modal, PageHeader, Tabs } from '../components/ui'
import { PRIORITY_LABELS, fmtDate } from '../lib/utils'

export default function Settings() {
  const { user, hasPerm, refreshUser } = useAuth()
  const toast = useToast()
  const qc = useQueryClient()
  const canCategories = hasPerm('category.manage')
  const canOrg = hasPerm('user.manage')
  const canSettings = hasPerm('settings.manage')

  const tabs = [
    { key: 'profile', label: 'Mon profil' },
    { key: 'security', label: 'Sécurité' },
    { key: 'notifications', label: 'Notifications' },
    ...(canCategories ? [{ key: 'categories', label: 'Catégories de tickets' }] : []),
    ...(canOrg ? [{ key: 'org', label: 'Départements & compétences' }] : []),
    ...(canSettings ? [{ key: 'email', label: 'Email entrant' }] : []),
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

  // Préférences de notification
  const NOTIF_KINDS: { key: string; label: string }[] = [
    { key: 'info', label: 'Informations générales' },
    { key: 'ticket', label: 'Tickets' },
    { key: 'assignment', label: 'Affectations' },
    { key: 'status', label: "Changements de statut" },
    { key: 'comment', label: 'Commentaires' },
    { key: 'sla', label: 'Alertes SLA & escalades' },
    { key: 'resolution', label: 'Résolutions' },
    { key: 'change', label: 'Changements' },
    { key: 'problem', label: 'Problèmes' },
    { key: 'approval', label: 'Approbations & demandes de service' },
    { key: 'asset', label: 'Parc informatique (échéances & garanties)' },
  ]
  const notifPrefs = useQuery({
    queryKey: ['notification-preferences'],
    queryFn: () => api<any>('/notifications/preferences/'),
  })
  const [prefForm, setPrefForm] = useState<{ email_enabled: boolean; in_app_enabled: boolean; muted_kinds: string[] }>({
    email_enabled: true, in_app_enabled: true, muted_kinds: [],
  })
  useEffect(() => {
    if (notifPrefs.data) {
      setPrefForm({
        email_enabled: !!notifPrefs.data.email_enabled,
        in_app_enabled: !!notifPrefs.data.in_app_enabled,
        muted_kinds: notifPrefs.data.muted_kinds || [],
      })
    }
  }, [notifPrefs.data])
  const savePrefs = useMutation({
    mutationFn: () => api('/notifications/preferences/', { method: 'PATCH', body: prefForm }),
    onSuccess: () => {
      toast.success('Préférences de notification enregistrées.')
      qc.invalidateQueries({ queryKey: ['notification-preferences'] })
    },
    onError: (e: any) => toast.error(e),
  })
  const toggleMuted = (kind: string) => {
    setPrefForm((prev) => ({
      ...prev,
      muted_kinds: prev.muted_kinds.includes(kind)
        ? prev.muted_kinds.filter((k) => k !== kind)
        : [...prev.muted_kinds, kind],
    }))
  }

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

  // Email entrant (création de tickets / commentaires par email)
  const inboundCfg = useQuery({
    queryKey: ['inbound-config'],
    queryFn: () => api<any>('/inbound/config/'),
    enabled: canSettings,
  })
  const inboundLogs = useQuery({
    queryKey: ['inbound-emails'],
    queryFn: () => api<any[]>('/inbound/emails/', { params: { limit: 50 } }),
    enabled: canSettings && tab === 'email',
  })
  const emptyEmailForm = {
    address: '', imap_host: '', imap_port: 993, imap_user: '', imap_password: '',
    imap_ssl: true, imap_folder: 'INBOX', polling_enabled: true, allowed_domains: '',
  }
  const [emailForm, setEmailForm] = useState<any>(emptyEmailForm)
  useEffect(() => {
    const c = inboundCfg.data
    if (c) {
      setEmailForm({
        address: c.address || '', imap_host: c.imap_host || '', imap_port: c.imap_port || 993,
        imap_user: c.imap_user || '', imap_password: '', imap_ssl: !!c.imap_ssl,
        imap_folder: c.imap_folder || 'INBOX', polling_enabled: !!c.polling_enabled,
        allowed_domains: c.allowed_domains || '',
      })
    }
  }, [inboundCfg.data])
  const saveInbound = useMutation({
    mutationFn: () => {
      const payload: any = {
        address: emailForm.address.trim(), imap_host: emailForm.imap_host.trim(),
        imap_port: Number(emailForm.imap_port) || 993, imap_user: emailForm.imap_user.trim(),
        imap_ssl: !!emailForm.imap_ssl, imap_folder: emailForm.imap_folder.trim() || 'INBOX',
        polling_enabled: !!emailForm.polling_enabled, allowed_domains: emailForm.allowed_domains,
      }
      if (emailForm.imap_password) payload.imap_password = emailForm.imap_password
      return api<any>('/inbound/config/', { method: 'PATCH', body: payload })
    },
    onSuccess: () => {
      toast.success('Configuration email entrant enregistrée.')
      setEmailForm((f: any) => ({ ...f, imap_password: '' }))
      qc.invalidateQueries({ queryKey: ['inbound-config'] })
    },
    onError: (e: any) => toast.error(e),
  })
  const testInbound = useMutation({
    mutationFn: () => api<any>('/inbound/config/test/', { method: 'POST', body: {} }),
    onSuccess: (res: any) => {
      if (res.ok) toast.success('Connexion IMAP réussie.')
      else toast.error(res.error || 'Connexion IMAP impossible.')
      qc.invalidateQueries({ queryKey: ['inbound-config'] })
    },
    onError: (e: any) => toast.error(e),
  })
  const regenToken = useMutation({
    mutationFn: () => api<any>('/inbound/config/', { method: 'PATCH', body: { regenerate_token: true } }),
    onSuccess: () => {
      toast.success("Jeton d'entrée régénéré.")
      qc.invalidateQueries({ queryKey: ['inbound-config'] })
    },
    onError: (e: any) => toast.error(e),
  })
  const [copied, setCopied] = useState('')
  const copyText = async (label: string, value: string) => {
    try {
      await navigator.clipboard.writeText(value)
      setCopied(label)
      setTimeout(() => setCopied(''), 1800)
      toast.success('Copié dans le presse-papiers.')
    } catch {
      toast.error('Copie impossible.')
    }
  }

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

      {tab === 'notifications' && (
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="card p-5">
            <h3 className="mb-1 flex items-center gap-1.5 text-sm font-semibold"><Bell className="h-4 w-4" /> Canaux</h3>
            <p className="mb-4 text-xs text-zinc-500">Choisissez comment vous souhaitez être notifié.</p>
            <div className="space-y-3">
              <label className="flex cursor-pointer items-start gap-3 rounded-xl border p-3 transition hover:border-brand-300">
                <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500"
                  checked={prefForm.in_app_enabled}
                  onChange={(e) => setPrefForm({ ...prefForm, in_app_enabled: e.target.checked })} />
                <span>
                  <span className="block text-sm font-medium">Notifications in-app</span>
                  <span className="block text-xs text-zinc-500">Cloche et centre de notifications.</span>
                </span>
              </label>
              <label className="flex cursor-pointer items-start gap-3 rounded-xl border p-3 transition hover:border-brand-300">
                <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500"
                  checked={prefForm.email_enabled}
                  onChange={(e) => setPrefForm({ ...prefForm, email_enabled: e.target.checked })} />
                <span>
                  <span className="block text-sm font-medium">Notifications email</span>
                  <span className="block text-xs text-zinc-500">Envoi sur {user?.email}.</span>
                </span>
              </label>
            </div>
          </div>
          <div className="card p-5 lg:col-span-2">
            <h3 className="mb-1 flex items-center gap-1.5 text-sm font-semibold"><Mail className="h-4 w-4" /> Types d'événements</h3>
            <p className="mb-4 text-xs text-zinc-500">Décochez les événements que vous ne souhaitez plus recevoir (in-app et email).</p>
            {notifPrefs.isLoading && <LoadingBlock />}
            <div className="grid gap-2 sm:grid-cols-2">
              {NOTIF_KINDS.map((k) => {
                const active = !prefForm.muted_kinds.includes(k.key)
                return (
                  <label key={k.key} className="flex cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-2 text-sm transition hover:border-brand-300">
                    <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500"
                      checked={active} onChange={() => toggleMuted(k.key)} />
                    <span className={active ? '' : 'text-zinc-400 line-through'}>{k.label}</span>
                  </label>
                )
              })}
            </div>
            <div className="mt-4 flex justify-end">
              <button className="btn-primary btn-sm" disabled={savePrefs.isPending || notifPrefs.isLoading} onClick={() => savePrefs.mutate()}>
                Enregistrer les préférences
              </button>
            </div>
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

      {tab === 'email' && canSettings && (
        <div className="space-y-5">
          <div className="card p-5">
            <h3 className="mb-1 flex items-center gap-1.5 text-sm font-semibold"><Mail className="h-4 w-4" /> Réception des emails</h3>
            <p className="mb-4 text-xs text-zinc-500">
              Tout email envoyé à l'adresse ci-dessous crée automatiquement un ticket (ou ajoute un commentaire si l'objet contient
              un numéro <span className="font-mono">[TK-…]</span>). Les réponses du demandeur sur un ticket résolu le rouvrent.
            </p>
            {inboundCfg.isLoading && <LoadingBlock />}
            {inboundCfg.data && (
              <div className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border bg-zinc-50/60 p-3 dark:bg-zinc-800/30">
                    <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-500">Adresse de réception</p>
                    <p className="mt-1 flex items-center justify-between gap-2">
                      <span className="font-mono text-sm font-semibold">{inboundCfg.data.address}</span>
                      <button className="btn-ghost btn-sm !px-2" title="Copier l'adresse" onClick={() => copyText('address', inboundCfg.data.address)}>
                        <Copy className="h-3.5 w-3.5" /> {copied === 'address' ? 'Copié' : ''}
                      </button>
                    </p>
                  </div>
                  <div className="rounded-xl border bg-zinc-50/60 p-3 dark:bg-zinc-800/30">
                    <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-500">État de la relève IMAP</p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                      <Badge tone={inboundCfg.data.imap_configured ? 'green' : 'amber'}>
                        {inboundCfg.data.imap_configured ? 'IMAP configuré' : 'IMAP non configuré'}
                      </Badge>
                      <Badge tone={inboundCfg.data.polling_enabled ? 'green' : 'neutral'}>
                        {inboundCfg.data.polling_enabled ? 'Relève active (chaque minute)' : 'Relève désactivée'}
                      </Badge>
                      {inboundCfg.data.last_polled_at && (
                        <span className="text-zinc-500">Dernière relève : {fmtDate(inboundCfg.data.last_polled_at)}</span>
                      )}
                    </div>
                    {inboundCfg.data.last_error && (
                      <p className="mt-2 rounded-lg bg-red-50 px-2.5 py-1.5 text-xs text-red-700 dark:bg-red-950/40 dark:text-red-300">
                        Dernière erreur : {inboundCfg.data.last_error}
                      </p>
                    )}
                    <div className="mt-2 flex gap-2">
                      <button className="btn-secondary btn-sm" disabled={testInbound.isPending} onClick={() => testInbound.mutate()}>
                        <Plug className="h-3.5 w-3.5" /> {testInbound.isPending ? 'Test…' : 'Tester la connexion IMAP'}
                      </button>
                    </div>
                  </div>
                </div>
                <div className="rounded-xl border border-dashed p-3">
                  <p className="text-[11px] font-medium uppercase tracking-wide text-zinc-500">Relais HTTP (webhook)</p>
                  <p className="mt-1 text-xs text-zinc-500">
                    Pour un relais SMTP / fournisseur d'email, envoyez le message brut vers cette URL avec l'en-tête
                    <span className="mx-1 font-mono">X-Inbound-Token</span> (ou paramètre <span className="font-mono">?token=</span>).
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <code className="flex-1 truncate rounded-lg bg-zinc-100 px-2.5 py-1.5 font-mono text-xs dark:bg-zinc-800">
                      {window.location.origin}{inboundCfg.data.webhook_url}
                    </code>
                    <button className="btn-secondary btn-sm" onClick={() => copyText('url', `${window.location.origin}${inboundCfg.data.webhook_url}`)}>
                      <Copy className="h-3.5 w-3.5" /> {copied === 'url' ? 'Copié' : 'Copier'}
                    </button>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <code className="flex-1 truncate rounded-lg bg-zinc-100 px-2.5 py-1.5 font-mono text-xs dark:bg-zinc-800">
                      {inboundCfg.data.webhook_token}
                    </code>
                    <button className="btn-secondary btn-sm" onClick={() => copyText('token', inboundCfg.data.webhook_token)}>
                      <Copy className="h-3.5 w-3.5" /> {copied === 'token' ? 'Copié' : 'Copier le jeton'}
                    </button>
                    <button
                      className="btn-ghost btn-sm text-amber-700 dark:text-amber-400"
                      disabled={regenToken.isPending}
                      onClick={() => { if (confirm("Régénérer le jeton ? L'ancien jeton sera immédiatement refusé.")) regenToken.mutate() }}
                    >
                      <RefreshCw className="h-3.5 w-3.5" /> Régénérer
                    </button>
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="card p-5">
            <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold"><Mail className="h-4 w-4" /> Configuration de la boîte</h3>
            {inboundCfg.isLoading ? <LoadingBlock /> : (
              <div className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Adresse de réception" hint="Ex. : support@helpdesk.com" required>
                    <input className="input" value={emailForm.address} onChange={(e) => setEmailForm({ ...emailForm, address: e.target.value })} placeholder="support@helpdesk.com" />
                  </Field>
                  <Field label="Domaines expéditeurs autorisés" hint="Séparés par des virgules. Vide = tous les domaines.">
                    <input className="input" value={emailForm.allowed_domains} onChange={(e) => setEmailForm({ ...emailForm, allowed_domains: e.target.value })} placeholder="entreprise.fr, filiale.fr" />
                  </Field>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Serveur IMAP" hint="Ex. : imap.gmail.com, outlook.office365.com">
                    <input className="input" value={emailForm.imap_host} onChange={(e) => setEmailForm({ ...emailForm, imap_host: e.target.value })} placeholder="imap.exemple.fr" />
                  </Field>
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="Port IMAP">
                      <input type="number" min={1} max={65535} className="input" value={emailForm.imap_port} onChange={(e) => setEmailForm({ ...emailForm, imap_port: e.target.value })} />
                    </Field>
                    <Field label="Dossier">
                      <input className="input" value={emailForm.imap_folder} onChange={(e) => setEmailForm({ ...emailForm, imap_folder: e.target.value })} placeholder="INBOX" />
                    </Field>
                  </div>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Utilisateur IMAP">
                    <input className="input" value={emailForm.imap_user} onChange={(e) => setEmailForm({ ...emailForm, imap_user: e.target.value })} placeholder="support@helpdesk.com" autoComplete="off" />
                  </Field>
                  <Field label="Mot de passe IMAP" hint={inboundCfg.data?.imap_password_set ? 'Mot de passe enregistré. Laissez vide pour le conserver.' : 'Aucun mot de passe enregistré.'}>
                    <input type="password" className="input" value={emailForm.imap_password} onChange={(e) => setEmailForm({ ...emailForm, imap_password: e.target.value })} placeholder={inboundCfg.data?.imap_password_set ? '••••••••' : 'Mot de passe ou mot de passe d’application'} autoComplete="new-password" />
                  </Field>
                </div>
                <div className="flex flex-wrap gap-5 text-sm">
                  <label className="flex cursor-pointer items-center gap-2">
                    <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500"
                      checked={!!emailForm.imap_ssl} onChange={(e) => setEmailForm({ ...emailForm, imap_ssl: e.target.checked })} />
                    Connexion SSL/TLS
                  </label>
                  <label className="flex cursor-pointer items-center gap-2">
                    <input type="checkbox" className="h-4 w-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-500"
                      checked={!!emailForm.polling_enabled} onChange={(e) => setEmailForm({ ...emailForm, polling_enabled: e.target.checked })} />
                    Relevé automatique de la boîte (toutes les minutes)
                  </label>
                </div>
                <div className="flex justify-end">
                  <button className="btn-primary btn-sm" disabled={!emailForm.address.trim() || saveInbound.isPending} onClick={() => saveInbound.mutate()}>
                    Enregistrer la configuration
                  </button>
                </div>
              </div>
            )}
          </div>

          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
              <div>
                <h3 className="text-sm font-semibold">Emails entrants récents</h3>
                <p className="text-xs text-zinc-500">Journal des 50 derniers messages traités (créations de tickets, commentaires, ignorés).</p>
              </div>
              <button className="btn-secondary btn-sm" onClick={() => inboundLogs.refetch()} disabled={inboundLogs.isFetching}>
                <RefreshCw className="h-3.5 w-3.5" /> Actualiser
              </button>
            </div>
            {inboundLogs.isLoading && <LoadingBlock />}
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead><tr><th>Reçu le</th><th>Expéditeur</th><th>Objet</th><th>Action</th><th>Ticket</th><th>Détail</th></tr></thead>
                <tbody>
                  {(inboundLogs.data || []).map((row: any) => (
                    <tr key={row.id}>
                      <td className="whitespace-nowrap text-xs text-zinc-500">{fmtDate(row.created_at)}</td>
                      <td className="text-xs">
                        <p className="font-medium">{row.sender_name || row.sender}</p>
                        {row.sender_name && <p className="text-zinc-500">{row.sender}</p>}
                      </td>
                      <td className="max-w-[240px] truncate text-xs">{row.subject || '—'}</td>
                      <td>
                        <Badge tone={row.action === 'ticket_created' ? 'green' : row.action === 'comment_added' ? 'brand' : row.action === 'failed' ? 'red' : 'neutral'}>
                          {row.action_label}
                        </Badge>
                      </td>
                      <td className="text-xs">
                        {row.ticket ? <Link className="font-mono text-brand-600 hover:underline" to={`/tickets/${row.ticket.id}`}>{row.ticket.number}</Link> : <span className="text-zinc-400">—</span>}
                      </td>
                      <td className="max-w-[260px] truncate text-xs text-zinc-500" title={row.detail}>{row.detail || '—'}</td>
                    </tr>
                  ))}
                  {(inboundLogs.data || []).length === 0 && (
                    <tr><td colSpan={6} className="py-8 text-center text-sm text-zinc-500">Aucun email entrant traité pour le moment.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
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
