import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowRight, CheckCircle2, KeyRound, Loader2, LockKeyhole, LogIn, ShieldCheck, Sparkles } from 'lucide-react'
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

function BrandMark({ className = 'h-9 w-9' }: { className?: string }) {
  return (
    <span className={`relative flex ${className} items-center justify-center overflow-hidden rounded-xl bg-brand-500 text-white shadow-[inset_0_1px_0_rgba(255,255,255,.25)]`}>
      <span className="absolute inset-x-[22%] top-[28%] h-[3px] rounded-full bg-white/95" />
      <span className="absolute inset-x-[22%] top-[48%] h-[3px] w-[32%] rounded-full bg-white/60" />
      <span className="absolute bottom-[26%] left-[22%] h-[3px] w-[22%] rounded-full bg-white/35" />
    </span>
  )
}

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
    <div className="flex min-h-screen bg-canvas dark:bg-zinc-950">
      {/* Panneau éditorial */}
      <div className="relative hidden w-[46%] flex-col justify-between overflow-hidden bg-ink p-10 text-white lg:flex xl:p-14">
        <div className="pointer-events-none absolute inset-0 opacity-[0.07]" style={{ backgroundImage: 'linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)', backgroundSize: '44px 44px' }} />
        <div className="pointer-events-none absolute -right-28 -top-24 h-[420px] w-[420px] rounded-full bg-brand-500/25 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-40 -left-24 h-[420px] w-[420px] rounded-full bg-brand-400/15 blur-3xl" />

        <div className="relative flex items-center gap-3">
          <BrandMark />
          <div className="flex flex-col leading-none">
            <span className="text-[17px] font-semibold tracking-tight">Helpdesk</span>
            <span className="mt-1 text-[9.5px] font-semibold uppercase tracking-[0.24em] text-brand-300">ITSM Suite</span>
          </div>
        </div>

        <div className="relative max-w-lg">
          <p className="mb-4 inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.06] px-3 py-1 text-[11px] font-medium text-brand-200">
            <Sparkles className="h-3 w-3" /> Plateforme ITIL 4 · Support augmenté par IA
          </p>
          <h1 className="text-[34px] font-semibold leading-[1.14] tracking-tight text-white">
            Le support IT,<br />clair et maîtrisé.
          </h1>
          <p className="mt-5 max-w-md text-[14.5px] leading-relaxed text-ink-300">
            Incidents, demandes, problèmes, changements, SLA, parc informatique et base de connaissances — réunis dans un poste de travail unique.
          </p>
          <div className="mt-8 grid max-w-md grid-cols-2 gap-2.5 text-[12.5px]">
            {['SLA ouvrés & pauses', 'Assistant IA intégré', 'Parc IT & licences', 'CAB & approbations'].map((f) => (
              <span key={f} className="flex items-center gap-2 rounded-xl border border-white/[0.08] bg-white/[0.04] px-3 py-2 text-ink-300">
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-brand-400" /> {f}
              </span>
            ))}
          </div>
        </div>

        <p className="relative text-[11px] text-ink-400">© {new Date().getFullYear()} Helpdesk ITSM — plateforme professionnelle de gestion de tickets.</p>
      </div>

      {/* Formulaire */}
      <div className="flex flex-1 items-center justify-center px-5 py-10 sm:px-8">
        <div className="w-full max-w-[420px]">
          <div className="mb-7 flex items-center gap-2.5 lg:hidden">
            <BrandMark className="h-8 w-8" />
            <div className="flex flex-col leading-none">
              <span className="text-[15px] font-semibold tracking-tight">Helpdesk</span>
              <span className="mt-1 text-[9px] font-semibold uppercase tracking-[0.22em] text-brand-600 dark:text-brand-400">ITSM Suite</span>
            </div>
          </div>

          <div className="mb-6">
            <h2 className="text-[26px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">
              {mode === 'login' ? 'Connexion' : mode === 'forgot' ? 'Mot de passe oublié' : 'Nouveau mot de passe'}
            </h2>
            <p className="mt-1.5 text-sm text-zinc-500 dark:text-zinc-400">
              {mode === 'login' ? 'Accédez à votre espace de support.' : mode === 'forgot' ? 'Recevez un lien sécurisé pour définir un nouveau mot de passe.' : 'Choisissez un nouveau mot de passe sécurisé.'}
            </p>
          </div>

          <div className="card p-6 sm:p-7">
            {mode === 'login' && (
              <form onSubmit={submitLogin} className="space-y-4">
                {info && <div className="flex items-start gap-2 rounded-xl bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800 ring-1 ring-inset ring-emerald-200/70 dark:bg-emerald-950/60 dark:text-emerald-200 dark:ring-emerald-900">{info}</div>}
                {error && <div className="flex items-start gap-2 rounded-xl bg-red-50 px-3.5 py-2.5 text-sm text-red-700 ring-1 ring-inset ring-red-200/70 dark:bg-red-950/60 dark:text-red-300 dark:ring-red-900">{error}</div>}
                <Field label="Adresse email" required>
                  <input className="input h-10" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="prenom.nom@entreprise.fr" required autoFocus />
                </Field>
                <Field label="Mot de passe" required>
                  <input className="input h-10" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" required />
                </Field>
                {mfa && (
                  <Field label="Code d'authentification (MFA)" required>
                    <input className="input h-10 tracking-[0.3em]" inputMode="numeric" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))} placeholder="000000" required />
                  </Field>
                )}
                <button type="submit" className="btn-primary h-10 w-full" disabled={busy}>
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <LogIn className="h-4 w-4" />} Se connecter
                </button>
                <div className="flex items-center justify-between pt-0.5 text-xs">
                  <button type="button" className="font-medium text-zinc-500 transition hover:text-brand-700 dark:text-zinc-400 dark:hover:text-brand-300" onClick={() => { setMode('forgot'); setError(''); setInfo('') }}>
                    Mot de passe oublié ?
                  </button>
                  <span className="flex items-center gap-1 text-zinc-400"><LockKeyhole className="h-3 w-3" /> Session sécurisée JWT</span>
                </div>
              </form>
            )}

            {mode === 'forgot' && (
              <form onSubmit={submitForgot} className="space-y-4">
                {info && <div className="rounded-xl bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200">{info}</div>}
                {error && <div className="rounded-xl bg-red-50 px-3.5 py-2.5 text-sm text-red-700 dark:bg-red-950/60 dark:text-red-300">{error}</div>}
                <Field label="Adresse email" required>
                  <input className="input h-10" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="prenom.nom@entreprise.fr" required />
                </Field>
                <button type="submit" className="btn-primary h-10 w-full" disabled={busy}>{busy ? 'Envoi…' : 'Envoyer le lien'}</button>
                <button type="button" className="w-full text-center text-xs font-medium text-zinc-500 hover:text-brand-700" onClick={() => { setMode('login'); setInfo(''); setError('') }}>
                  Retour à la connexion
                </button>
              </form>
            )}

            {mode === 'reset' && (
              <form onSubmit={submitReset} className="space-y-4">
                {error && <div className="rounded-xl bg-red-50 px-3.5 py-2.5 text-sm text-red-700 dark:bg-red-950/60 dark:text-red-300">{error}</div>}
                <Field label="Nouveau mot de passe" hint="8 caractères minimum, pas trop commun." required>
                  <input className="input h-10" type="password" value={resetPwd} onChange={(e) => setResetPwd(e.target.value)} required minLength={8} />
                </Field>
                <button type="submit" className="btn-primary h-10 w-full" disabled={busy}>{busy ? 'Enregistrement…' : 'Réinitialiser le mot de passe'}</button>
                <button type="button" className="w-full text-center text-xs font-medium text-zinc-500 hover:text-brand-700" onClick={() => { setMode('login'); setError('') }}>
                  Retour à la connexion
                </button>
              </form>
            )}
          </div>

          <div className="mt-5 rounded-2xl border border-zinc-200/80 bg-white/70 p-4 dark:border-zinc-800 dark:bg-zinc-900/50">
            <p className="mb-2.5 flex flex-wrap items-center gap-1.5 text-[11.5px] font-medium text-zinc-600 dark:text-zinc-300">
              <ShieldCheck className="h-3.5 w-3.5 text-brand-600 dark:text-brand-400" /> Comptes de démonstration
              <span className="text-zinc-400">· mot de passe</span>
              <code className="rounded-md bg-zinc-100 px-1.5 py-0.5 font-mono text-[10.5px] text-zinc-700 dark:bg-zinc-800 dark:text-zinc-200">Demo@2026!</code>
            </p>
            <div className="grid grid-cols-2 gap-1">
              {DEMO_ACCOUNTS.map(([mail, label]) => (
                <button
                  key={mail}
                  type="button"
                  onClick={() => fillDemo(mail)}
                  className="group flex items-center justify-between gap-1 rounded-lg px-2 py-1.5 text-left transition hover:bg-brand-50 dark:hover:bg-brand-950/40"
                >
                  <span className="min-w-0">
                    <span className="block truncate font-mono text-[10.5px] text-zinc-700 group-hover:text-brand-800 dark:text-zinc-300 dark:group-hover:text-brand-300">{mail}</span>
                    <span className="block text-[10px] text-zinc-400">{label}</span>
                  </span>
                  <ArrowRight className="h-3 w-3 shrink-0 text-transparent transition group-hover:text-brand-500" />
                </button>
              ))}
            </div>
          </div>
          <p className="mt-4 text-center text-[11px] text-zinc-400">
            <KeyRound className="mr-1 inline h-3 w-3" /> Les comptes de démonstration sont fournis uniquement pour les tests locaux.
          </p>
        </div>
      </div>
    </div>
  )
}
