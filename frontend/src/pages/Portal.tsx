import { useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { AlertTriangle, ArrowRight, BookOpen, Bot, CheckCircle2, LifeBuoy, Send, Star, Ticket } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useToast } from '../lib/toast'
import { EmptyState, LoadingBlock, PageHeader, PriorityBadge, StatusBadge, TypeBadge } from '../components/ui'
import { fmtRelative } from '../lib/utils'

type Msg = { role: 'user' | 'bot'; text: string; links?: { label: string; url: string }[]; suggestions?: string[] }

export default function Portal() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()
  const [messages, setMessages] = useState<Msg[]>([
    { role: 'bot', text: "Bonjour ! Je suis l'assistant Helpdesk. Décrivez votre problème ou posez votre question : je peux chercher dans la base de connaissances et vous guider.", suggestions: ['Comment déclarer un incident ?', 'Où en est mon ticket ?', 'Problème de VPN'] },
  ])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [rating, setRating] = useState<{ id: number; score: number } | null>(null)
  const endRef = useRef<HTMLDivElement>(null)

  const { data: tickets, isLoading } = useQuery({
    queryKey: ['portal-my-tickets'],
    queryFn: () => api<any>('/tickets/', { params: { mine: 1, page_size: 6, ordering: '-updated_at' } }),
  })
  const { data: articles } = useQuery({
    queryKey: ['portal-articles'],
    queryFn: () => api<any>('/kb/articles/', { params: { page_size: 4, ordering: '-views' } }),
  })

  const ask = async (text?: string) => {
    const question = (text ?? input).trim()
    if (!question || sending) return
    setMessages((m) => [...m, { role: 'user', text: question }])
    setInput('')
    setSending(true)
    try {
      const res = await api<any>('/ai/assistant/', { method: 'POST', body: { message: question } })
      setMessages((m) => [...m, { role: 'bot', text: res.answer, links: res.links, suggestions: res.suggestions }])
    } catch (e: any) {
      setMessages((m) => [...m, { role: 'bot', text: "L'assistant est momentanément indisponible. Vous pouvez créer un ticket pour joindre le support." }])
    } finally {
      setSending(false)
      setTimeout(() => endRef.current?.scrollIntoView({ behavior: 'smooth' }), 50)
    }
  }

  const rate = async (ticketId: number, score: number, comment = '') => {
    setRating({ id: ticketId, score })
    try {
      await api(`/tickets/${ticketId}/rate/`, { method: 'POST', body: { score, comment } })
      toast.success('Merci pour votre évaluation !')
      qc.invalidateQueries({ queryKey: ['portal-my-tickets'] })
    } catch (e) {
      toast.error(e)
    } finally {
      setRating(null)
    }
  }

  return (
    <div>
      <PageHeader
        title={`Bonjour ${user?.first_name || user?.name || ''}`}
        subtitle="Votre espace libre-service : déclarez une demande, suivez vos tickets et trouvez des réponses."
        actions={
          <>
            <Link to="/tickets/nouveau?type=incident" className="btn-primary btn-sm"><AlertTriangle className="h-3.5 w-3.5" /> Déclarer un incident</Link>
            <Link to="/tickets/nouveau?type=request" className="btn-secondary btn-sm"><Ticket className="h-3.5 w-3.5" /> Demande de service</Link>
          </>
        }
      />

      <div className="grid gap-5 lg:grid-cols-5">
        <div className="space-y-3 lg:col-span-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Mes derniers tickets</h2>
            <Link to="/mes-tickets" className="link text-xs">Tout voir <ArrowRight className="inline h-3 w-3" /></Link>
          </div>
          {isLoading && <LoadingBlock />}
          {tickets && tickets.results.length === 0 && (
            <div className="card">
              <EmptyState
                icon={<LifeBuoy className="h-5 w-5" />}
                title="Aucun ticket pour le moment"
                description="Besoin d'aide ? Déclarez un incident ou créez une demande de service."
                action={<Link to="/tickets/nouveau" className="btn-primary btn-sm">Nouveau ticket</Link>}
              />
            </div>
          )}
          <div className="space-y-2.5">
            {(tickets?.results || []).map((t: any) => (
              <div key={t.id} className="card p-4 transition hover:border-brand-300 dark:hover:border-brand-700">
                <Link to={`/tickets/${t.id}`} className="block">
                  <div className="flex flex-wrap items-center gap-2 text-xs text-zinc-500">
                    <span className="font-mono font-medium text-zinc-700 dark:text-zinc-300">{t.number}</span>
                    <TypeBadge type={t.type} />
                    <PriorityBadge priority={t.priority} />
                    <StatusBadge status={t.status} />
                    <span className="ml-auto">{fmtRelative(t.updated_at)}</span>
                  </div>
                  <p className="mt-1.5 font-medium text-zinc-900 dark:text-zinc-100">{t.title}</p>
                  <p className="mt-0.5 text-xs text-zinc-500">Assigné à : {t.assignee?.name || 'en attente de prise en charge'}</p>
                </Link>
                {(t.status === 'resolved' || t.status === 'closed') && t.satisfaction_score === null && (
                  <div className="mt-3 flex flex-wrap items-center gap-2 border-t pt-3 text-sm">
                    <span className="flex items-center gap-1 text-xs text-zinc-500"><Star className="h-3.5 w-3.5" /> Évaluez la qualité du support :</span>
                    {[1, 2, 3, 4, 5].map((n) => (
                      <button
                        key={n}
                        disabled={rating?.id === t.id}
                        onClick={() => rate(t.id, n)}
                        className="rounded-md p-0.5 text-zinc-300 transition hover:text-amber-400 disabled:opacity-50"
                        title={`${n} / 5`}
                      >
                        <Star className="h-4 w-4 fill-current" />
                      </button>
                    ))}
                  </div>
                )}
                {t.satisfaction_score !== null && (
                  <p className="mt-2 flex items-center gap-1 border-t pt-2 text-xs text-emerald-600"><CheckCircle2 className="h-3.5 w-3.5" /> Vous avez évalué ce ticket : {t.satisfaction_score}/5</p>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-5 lg:col-span-2">
          <div className="card flex h-[420px] flex-col overflow-hidden">
            <div className="flex items-center gap-2 border-b px-4 py-3">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-950 dark:text-brand-300"><Bot className="h-4 w-4" /></span>
              <div>
                <p className="text-sm font-semibold">Assistant Helpdesk</p>
                <p className="text-[11px] text-zinc-500">Réponses issues de la base de connaissances — à valider avec un agent.</p>
              </div>
            </div>
            <div className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
              {messages.map((m, i) => (
                <div key={i} className={m.role === 'user' ? 'flex justify-end' : ''}>
                  <div className={m.role === 'user'
                    ? 'max-w-[85%] rounded-2xl rounded-br-md bg-brand-600 px-3.5 py-2 text-sm text-white'
                    : 'max-w-[92%] rounded-2xl rounded-bl-md bg-zinc-100 px-3.5 py-2.5 text-sm dark:bg-zinc-800'}>
                    <p className="whitespace-pre-line">{m.text}</p>
                    {m.links && m.links.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {m.links.map((l, j) => (
                          <button key={j} onClick={() => navigate(l.url)} className="rounded-full bg-white px-2.5 py-1 text-xs font-medium text-brand-700 ring-1 ring-brand-200 hover:bg-brand-50 dark:bg-zinc-900 dark:ring-brand-800">
                            {l.label}
                          </button>
                        ))}
                      </div>
                    )}
                    {m.suggestions && m.suggestions.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {m.suggestions.map((s, j) => (
                          <button key={j} onClick={() => ask(s)} className="rounded-full border px-2.5 py-1 text-xs text-zinc-600 hover:border-brand-300 hover:text-brand-700 dark:text-zinc-300">
                            {s}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              {sending && <p className="text-xs text-zinc-400">L'assistant réfléchit…</p>}
              <div ref={endRef} />
            </div>
            <form onSubmit={(e) => { e.preventDefault(); ask() }} className="flex gap-2 border-t p-3">
              <input className="input" placeholder="Écrivez votre question…" value={input} onChange={(e) => setInput(e.target.value)} />
              <button className="btn-primary !px-3" disabled={sending || !input.trim()}><Send className="h-4 w-4" /></button>
            </form>
          </div>

          <div className="card p-4">
            <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold"><BookOpen className="h-4 w-4" /> Articles populaires</h3>
            <div className="space-y-2">
              {(articles?.results || []).map((a: any) => (
                <Link key={a.id} to={`/connaissances?article=${a.id}`} className="block rounded-lg border px-3 py-2 text-sm transition hover:border-brand-300 hover:bg-brand-50/50 dark:hover:bg-brand-950/30">
                  <p className="font-medium">{a.title}</p>
                  <p className="mt-0.5 text-xs text-zinc-500">{a.category_name || 'Général'} · {a.views} vues</p>
                </Link>
              ))}
              {(articles?.results || []).length === 0 && <p className="text-sm text-zinc-500">Aucun article public disponible.</p>}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
