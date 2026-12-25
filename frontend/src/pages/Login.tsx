import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { KeyRound, LayoutGrid, Loader2, LogIn, ShieldCheck } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { extractMessage } from '../lib/api'
import { Field } from '../components/ui'

const DEMO_ACCOUNTS = [
  ['admin@helpdesk.local', 'Super Administrateur'],
  ['itsm@helpdesk.local', 'Administrateur ITSM'],
  ['manager@helpdesk.local', 'Responsable Support'],
  ['n1@helpdesk.local', 'Agent N1'],
  ['n2@helpdesk.local', 'Agent N2'],
  ['n3@helpdesk.local', 'Agent N3'],
  ['alice@helpdesk.local', 'Demandeur'],
  ['auditeur@helpdesk.local', 'Auditeur'],
]

export default function Login() {
  const { login, user } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [mode, setMode] = useState<'login' | 'forgot' | 'reset'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [otp, setOtp] = useState('')
  const [mfa, setMfa] = useState(false)
  const [info, setInfo] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (user) navigate(user.role === 'requester' ? '/portail' : '/', { replace: true })
  }, [user, navigate])

  useEffect(() => {
    if (params.get('reset_uid') && params.get('reset_token')) setMode('reset')
  }, [params])

  const submitLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const res = await login(email, password, otp)
      if (res.mfa_required) {
        setMfa(true)
        setError(res.detail || 'Code MFA requis.')
        return
      }
      navigate(res.user?.role === 'requester' ? '/portail' : '/', { replace: true })
    } catch (err: any) {
      setError(extractMessage(err?.data) || err.message || 'Échec de connexion.')
    } finally {
      setBusy(false)
    }
  }

  const submitForgot = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const res = await api('/auth/password-reset/', { method: 'POST', body: { email } })
      setInfo(res.detail || 'Si un compte existe pour cet email, un lien a été envoyé.')
    } catch (err: any) {
      setError(extractMessage(err?.data))
    } finally {
      setBusy(false)
    }
  }

  const [resetPwd, setResetPwd] = useState('')
  const submitReset = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const res = await api('/auth/password-reset/confirm/', {
        method: 'POST',
        body: { uid: params.get('reset_uid'), token: params.get('reset_token'), password: resetPwd },
      })
      setInfo(res.detail || 'Mot de passe mis à jour. Vous pouvez vous connecter.')
      setMode('login')
      setResetPwd('')
    } catch (err: any) {
      setError(extractMessage(err?.data))
    } finally {
      setBusy(false)
    }
  }

  const fillDemo = (mail: string) => {
    setEmail(mail)
    setPassword('Demo@2026!')
    setError('')
  }

  return (
    <div className="flex min-h-screen bg-zinc-50 dark:bg-zinc-950">
      <div className="relative hidden w-[46%] flex-col justify-between overflow-hidden bg-brand-700 p-10 text-white lg:flex">
        <div className="absolute -right-24 -top-24 h-80 w-80 rounded-full bg-brand-500/40 blur-3xl" />
        <div className="absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-indigo-400/20 blur-3xl" />
        <div className="relative flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/15">
            <LayoutGrid className="h-5 w-5" />
          </span>
          <span className="text-lg font-semibold tracking-tight">Helpdesk · ITSM</span>
        </div>
        <div className="relative max-w-md">
          <h1 className="text-3xl font-semibold leading-tight tracking-tight">
            La gestion de vos services IT, centralisée et maîtrisée.
          </h1>
          <p className="mt-4 text-[15px] leading-relaxed text-indigo-100">
            Incidents, demandes, problèmes, changements, SLA, parc informatique et base de connaissances — dans une plateforme unique alignée sur ITIL 4.
          </p>
          <div className="mt-8 flex flex-wrap gap-2 text-xs">
            {['ITIL 4', 'SLA & calendriers ouvrés', 'IA d\'assistance', 'Parc IT', 'CAB & approbations'].map((f) => (
              <span key={f} className="rounded-full bg-white/10 px-3 py-1 ring-1 ring-white/15">{f}</span>
            ))}
          </div>
        </div>
        <p className="relative text-xs text-indigo-200">© {new Date().getFullYear()} Helpdesk ITSM — plateforme professionnelle de gestion de tickets.</p>
      </div>

      <div className="flex flex-1 items-center justify-center p-6">
        <div className="w-full max-w-md">
          <div className="mb-6 flex items-center gap-2 lg:hidden">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white"><LayoutGrid className="h-4 w-4" /></span>
            <span className="font-semibold">Helpdesk · ITSM</span>
          </div>

          <div className="card p-6 sm:p-7">
            {mode === 'login' && (
              <form onSubmit={submitLogin} className="space-y-4">
                <div>
                  <h2 className="text-xl font-semibold tracking-tight">Connexion</h2>
                  <p className="mt-1 text-sm text-zinc-500">Accédez à votre espace de support.</p>
                </div>
                {info && <div className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">{info}</div>}
                {error && <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">{error}</div>}
                <Field label="Adresse email" required>
                  <input className="input" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="prenom.nom@entreprise.fr" required autoFocus />
                </Field>
                <Field label="Mot de passe" required>
                  <input className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" required />
                </Field>
                {mfa && (
                  <Field label="Code d'authentification (MFA)" required>
                    <input className="input tracking-[0.3em]" inputMode="numeric" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))} placeholder="000000" required />
                  </Field>
                )}
                <button type="submit" className="btn-primary w-full" disabled={busy}>
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <LogIn className="h-4 w-4" />} Se connecter
                </button>
                <button type="button" className="w-full text-center text-xs text-zinc-500 hover:text-brand-600" onClick={() => { setMode('forgot'); setError(''); setInfo('') }}>
                  Mot de passe oublié ?
                </button>
              </form>
            )}

            {mode === 'forgot' && (
              <form onSubmit={submitForgot} className="space-y-4">
                <div>
                  <h2 className="flex items-center gap-2 text-xl font-semibold tracking-tight"><KeyRound className="h-5 w-5" /> Mot de passe oublié</h2>
                  <p className="mt-1 text-sm text-zinc-500">Recevez un lien sécurisé pour définir un nouveau mot de passe.</p>
                </div>
                {info && <div className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">{info}</div>}
                {error && <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">{error}</div>}
                <Field label="Adresse email" required>
                  <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
                </Field>
                <button type="submit" className="btn-primary w-full" disabled={busy}>{busy ? 'Envoi…' : 'Envoyer le lien'}</button>
                <button type="button" className="w-full text-center text-xs text-zinc-500 hover:text-brand-600" onClick={() => { setMode('login'); setInfo(''); setError('') }}>
                  Retour à la connexion
                </button>
              </form>
            )}

            {mode === 'reset' && (
              <form onSubmit={submitReset} className="space-y-4">
                <h2 className="text-xl font-semibold tracking-tight">Nouveau mot de passe</h2>
                {error && <div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">{error}</div>}
                <Field label="Nouveau mot de passe" hint="8 caractères minimum, pas trop commun." required>
                  <input className="input" type="password" value={resetPwd} onChange={(e) => setResetPwd(e.target.value)} required minLength={8} />
                </Field>
                <button type="submit" className="btn-primary w-full" disabled={busy}>{busy ? 'Enregistrement…' : 'Réinitialiser le mot de passe'}</button>
                <button type="button" className="w-full text-center text-xs text-zinc-500 hover:text-brand-600" onClick={() => { setMode('login'); setError('') }}>
                  Retour à la connexion
                </button>
              </form>
            )}
          </div>

          <div className="mt-5 rounded-xl border border-dashed bg-white/60 p-4 text-xs dark:bg-zinc-900/60">
            <p className="mb-2 flex items-center gap-1.5 font-medium text-zinc-600 dark:text-zinc-300">
              <ShieldCheck className="h-3.5 w-3.5" /> Comptes de démonstration — mot de passe <code className="rounded bg-zinc-100 px-1 dark:bg-zinc-800">Demo@2026!</code>
            </p>
            <div className="grid grid-cols-2 gap-1.5">
              {DEMO_ACCOUNTS.map(([mail, label]) => (
                <button key={mail} type="button" onClick={() => fillDemo(mail)} className="rounded-md px-2 py-1.5 text-left text-zinc-600 transition hover:bg-brand-50 hover:text-brand-700 dark:text-zinc-400 dark:hover:bg-brand-950">
                  <span className="block truncate font-mono text-[10.5px]">{mail}</span>
                  <span className="block text-[10px] text-zinc-400">{label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
