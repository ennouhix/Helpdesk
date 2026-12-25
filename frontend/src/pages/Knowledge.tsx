import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { BookOpen, Eye, Pencil, Plus, Search, ThumbsDown, ThumbsUp, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useToast } from '../lib/toast'
import { Badge, EmptyState, ErrorState, Field, LoadingBlock, Modal, PageHeader } from '../components/ui'
import { fmtDate } from '../lib/utils'

export default function Knowledge() {
  const { hasPerm } = useAuth()
  const canManage = hasPerm('kb.manage')
  const toast = useToast()
  const qc = useQueryClient()
  const [sp, setSp] = useSearchParams()
  const [q, setQ] = useState(sp.get('q') || '')
  const [category, setCategory] = useState('')
  const [readerId, setReaderId] = useState<string | null>(sp.get('article'))
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<any>(null)
  const [form, setForm] = useState<any>({ title: '', summary: '', body: '', category: '', is_public: true, status: 'published', tags: '' })
  const [newCategory, setNewCategory] = useState('')
  const [showNewCat, setShowNewCat] = useState(false)

  const categories = useQuery({ queryKey: ['kb-categories'], queryFn: () => api<any>('/kb/categories/', { params: { page_size: 100 } }) })
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['kb-articles', q, category],
    queryFn: () => api<any>('/kb/articles/', { params: { q: q || undefined, category: category || undefined, page_size: 50, ordering: '-updated_at' } }),
  })
  const article = useQuery({
    queryKey: ['kb-article', readerId],
    queryFn: () => api<any>(`/kb/articles/${readerId}/`),
    enabled: !!readerId,
  })

  useEffect(() => {
    const a = sp.get('article')
    if (a) setReaderId(a)
    const query = sp.get('q')
    if (query !== null) setQ(query)
  }, [sp])

  const openReader = (id: number) => {
    setReaderId(String(id))
    const next = new URLSearchParams(sp)
    next.set('article', String(id))
    setSp(next, { replace: true })
  }
  const closeReader = () => {
    setReaderId(null)
    const next = new URLSearchParams(sp)
    next.delete('article')
    setSp(next, { replace: true })
  }

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['kb-articles'] })
    qc.invalidateQueries({ queryKey: ['kb-article'] })
    qc.invalidateQueries({ queryKey: ['kb-categories'] })
  }

  const save = useMutation({
    mutationFn: () => {
      const body = {
        title: form.title.trim(), summary: form.summary, body: form.body,
        category: form.category ? Number(form.category) : null, is_public: form.is_public, status: form.status,
        tags: form.tags.split(',').map((t: string) => t.trim()).filter(Boolean),
      }
      return editing ? api(`/kb/articles/${editing.id}/`, { method: 'PATCH', body }) : api('/kb/articles/', { method: 'POST', body })
    },
    onSuccess: (a: any) => {
      toast.success(editing ? 'Article mis à jour.' : 'Article créé.')
      setModalOpen(false)
      setEditing(null)
      invalidate()
      if (readerId && String(a.id) === String(readerId)) {
        qc.setQueryData(['kb-article', readerId], a)
      }
    },
    onError: (e: any) => toast.error(e),
  })

  const remove = useMutation({
    mutationFn: (id: number) => api(`/kb/articles/${id}/`, { method: 'DELETE' }),
    onSuccess: () => {
      toast.success('Article supprimé.')
      closeReader()
      invalidate()
    },
    onError: (e: any) => toast.error(e),
  })

  const feedback = useMutation({
    mutationFn: ({ id, helpful }: { id: number; helpful: boolean }) => api(`/kb/articles/${id}/feedback/`, { method: 'POST', body: { is_helpful: helpful } }),
    onSuccess: (a: any) => {
      toast.success('Merci pour votre retour !')
      qc.setQueryData(['kb-article', readerId], a)
      qc.invalidateQueries({ queryKey: ['kb-articles'] })
    },
    onError: (e: any) => toast.error(e),
  })

  const addCategory = useMutation({
    mutationFn: () => api('/kb/categories/', { method: 'POST', body: { name: newCategory.trim() } }),
    onSuccess: (c: any) => {
      toast.success('Catégorie créée.')
      setNewCategory('')
      setShowNewCat(false)
      invalidate()
      setForm((f: any) => ({ ...f, category: String(c.id) }))
    },
    onError: (e: any) => toast.error(e),
  })

  const openCreate = () => {
    setEditing(null)
    setForm({ title: '', summary: '', body: '', category: '', is_public: true, status: 'published', tags: '' })
    setModalOpen(true)
  }
  const openEdit = (a: any) => {
    setEditing(a)
    setForm({ title: a.title, summary: a.summary || '', body: a.body, category: a.category || '', is_public: a.is_public, status: a.status, tags: (a.tags || []).join(', ') })
    setModalOpen(true)
  }

  const articles = data?.results || []
  const current = article.data || (articles.find((a: any) => String(a.id) === String(readerId)) || null)

  return (
    <div>
      <PageHeader
        title="Base de connaissances"
        subtitle="Articles techniques, guides utilisateurs, procédures, FAQ et erreurs connues."
        actions={canManage && <button className="btn-primary btn-sm" onClick={openCreate}><Plus className="h-3.5 w-3.5" /> Nouvel article</button>}
      />

      <div className="mb-4 flex flex-wrap gap-2.5">
        <div className="relative min-w-[220px] flex-1 sm:max-w-md">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
          <input className="input h-9 pl-9" placeholder="Rechercher dans les articles (titre, contenu, tags)…" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <select className="input h-9 w-48" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">Toutes les catégories</option>
          {(categories.data?.results || []).map((c: any) => <option key={c.id} value={c.id}>{c.name} ({c.article_count})</option>)}
        </select>
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger la base de connaissances." onRetry={() => refetch()} />}

      {data && (
        articles.length === 0 ? (
          <div className="card"><EmptyState icon={<BookOpen className="h-5 w-5" />} title="Aucun article" description="Aucun article ne correspond à votre recherche." /></div>
        ) : (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {articles.map((a: any) => (
              <button key={a.id} onClick={() => openReader(a.id)} className="card flex flex-col p-4 text-left transition hover:border-brand-300 hover:shadow-md dark:hover:border-brand-700">
                <div className="mb-2 flex flex-wrap items-center gap-1.5">
                  {a.category_name && <Badge tone="brand">{a.category_name}</Badge>}
                  {!a.is_public && <Badge tone="amber">Interne</Badge>}
                  {a.status === 'draft' && <Badge tone="neutral">Brouillon</Badge>}
                  {a.status === 'archived' && <Badge tone="neutral">Archivé</Badge>}
                </div>
                <h3 className="font-semibold leading-snug text-zinc-900 dark:text-zinc-100">{a.title}</h3>
                <p className="mt-1.5 line-clamp-2 flex-1 text-sm text-zinc-500">{a.summary || a.body.slice(0, 140)}</p>
                <div className="mt-3 flex flex-wrap items-center gap-2 border-t pt-2.5 text-[11px] text-zinc-500">
                  <span className="flex items-center gap-1"><Eye className="h-3 w-3" /> {a.views}</span>
                  {a.helpful_percent !== null && <span className="flex items-center gap-1 text-emerald-600"><ThumbsUp className="h-3 w-3" /> {a.helpful_percent}% utile</span>}
                  <span className="ml-auto">{fmtDate(a.updated_at, false)}</span>
                </div>
              </button>
            ))}
          </div>
        )
      )}

      {/* Lecteur d'article */}
      <Modal
        open={!!readerId && !!current}
        onClose={closeReader}
        title={current?.title || ''}
        size="lg"
        footer={
          current && (
            <div className="flex w-full flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm">
                <span className="text-xs text-zinc-500">Cet article vous a-t-il été utile ?</span>
                <button
                  className={`btn-secondary btn-sm ${current.my_feedback === true ? '!border-emerald-400 !bg-emerald-50 !text-emerald-700 dark:!bg-emerald-950' : ''}`}
                  onClick={() => feedback.mutate({ id: current.id, helpful: true })}
                  disabled={feedback.isPending}
                >
                  <ThumbsUp className="h-3.5 w-3.5" /> Oui ({current.helpful_count})
                </button>
                <button
                  className={`btn-secondary btn-sm ${current.my_feedback === false ? '!border-red-400 !bg-red-50 !text-red-700 dark:!bg-red-950' : ''}`}
                  onClick={() => feedback.mutate({ id: current.id, helpful: false })}
                  disabled={feedback.isPending}
                >
                  <ThumbsDown className="h-3.5 w-3.5" /> Non ({current.not_helpful_count})
                </button>
              </div>
              {canManage && (
                <div className="flex gap-1.5">
                  <button className="btn-secondary btn-sm" onClick={() => openEdit(current)}><Pencil className="h-3.5 w-3.5" /> Modifier</button>
                  <button className="btn-danger btn-sm" onClick={() => { if (confirm('Supprimer cet article ?')) remove.mutate(current.id) }}><Trash2 className="h-3.5 w-3.5" /></button>
                </div>
              )}
            </div>
          )
        }
      >
        {current && (
          <div>
            <div className="mb-3 flex flex-wrap items-center gap-1.5">
              {current.category_name && <Badge tone="brand">{current.category_name}</Badge>}
              {!current.is_public && <Badge tone="amber">Article interne</Badge>}
              <span className="text-xs text-zinc-500">par {current.author?.name || '—'} · maj {fmtDate(current.updated_at)} · {current.views} vues</span>
            </div>
            {current.summary && <p className="mb-3 rounded-lg bg-zinc-50 px-3 py-2 text-sm text-zinc-600 dark:bg-zinc-800/60 dark:text-zinc-300">{current.summary}</p>}
            <div className="whitespace-pre-line text-sm leading-relaxed text-zinc-700 dark:text-zinc-200">{current.body}</div>
            {current.tags?.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-1.5 border-t pt-3">
                {current.tags.map((t: string) => <span key={t} className="rounded-full bg-zinc-100 px-2 py-0.5 text-[11px] text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">#{t}</span>)}
              </div>
            )}
            {current.problem_number && <p className="mt-3 text-xs text-zinc-500">Erreur connue liée au problème <strong>{current.problem_number}</strong>.</p>}
          </div>
        )}
      </Modal>

      {/* Éditeur */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Modifier « ${editing.title} »` : 'Nouvel article'}
        size="lg"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setModalOpen(false)}>Annuler</button>
            <button className="btn-primary" disabled={form.title.trim().length < 3 || form.body.trim().length < 10 || save.isPending} onClick={() => save.mutate()}>{editing ? 'Enregistrer' : 'Publier'}</button>
          </>
        }
      >
        <div className="space-y-3">
          <Field label="Titre" required><input className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Ex. : Comment se connecter au VPN" /></Field>
          <Field label="Résumé" hint="Affiché dans la liste des articles et les suggestions IA.">
            <textarea className="input min-h-[55px] text-sm" value={form.summary} onChange={(e) => setForm({ ...form, summary: e.target.value })} maxLength={600} />
          </Field>
          <Field label="Contenu" required hint="Formatez librement ; les sauts de ligne sont conservés.">
            <textarea className="input min-h-[200px] font-mono text-[13px]" value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} placeholder="1. Ouvrez…&#10;2. Cliquez sur…" />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Catégorie">
              <div className="flex gap-1.5">
                <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                  <option value="">— Sans catégorie —</option>
                  {(categories.data?.results || []).map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
                <button type="button" className="btn-secondary btn-sm !px-2" onClick={() => setShowNewCat((v) => !v)} title="Nouvelle catégorie"><Plus className="h-3.5 w-3.5" /></button>
              </div>
              {showNewCat && (
                <div className="mt-1.5 flex gap-1.5">
                  <input className="input h-8 text-xs" placeholder="Nom de la catégorie" value={newCategory} onChange={(e) => setNewCategory(e.target.value)} />
                  <button type="button" className="btn-primary btn-sm" disabled={!newCategory.trim() || addCategory.isPending} onClick={() => addCategory.mutate()}>Créer</button>
                </div>
              )}
            </Field>
            <Field label="Statut & visibilité">
              <div className="flex gap-2">
                <select className="input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                  <option value="published">Publié</option>
                  <option value="draft">Brouillon</option>
                  <option value="archived">Archivé</option>
                </select>
                <select className="input" value={form.is_public ? 'public' : 'internal'} onChange={(e) => setForm({ ...form, is_public: e.target.value === 'public' })}>
                  <option value="public">Public (portail)</option>
                  <option value="internal">Interne (agents)</option>
                </select>
              </div>
            </Field>
          </div>
          <Field label="Tags" hint="Séparés par des virgules.">
            <input className="input" value={form.tags} onChange={(e) => setForm({ ...form, tags: e.target.value })} placeholder="vpn, réseau, guide" />
          </Field>
        </div>
      </Modal>
    </div>
  )
}
