import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Bell, BookOpen, Boxes, CheckCheck, ChevronDown, Columns3, FilePlus2, Headphones, Inbox,
  LayoutDashboard, LifeBuoy, LogOut, Menu, Moon, Search, Settings, ShieldCheck, Sun, Ticket as TicketIcon,
  Users, UsersRound, X, GitPullRequest, Timer, BarChart3, CircleDot, Command,
  PanelLeftClose, PanelLeftOpen, Loader2, LayoutGrid,
} from 'lucide-react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useToast } from '../lib/toast'
import { cn, fmtRelative, ROLE_LABELS } from '../lib/utils'
import { Avatar } from './ui'

type NavItem = { to: string; label: string; icon: any; perm?: string | string[]; end?: boolean }
type NavSection = { title: string; items: NavItem[] }

const NAV: NavSection[] = [
  {
    title: 'Principal',
    items: [
      { to: '/', label: 'Dashboard', icon: LayoutDashboard, perm: 'report.view', end: true },
      { to: '/portail', label: 'Portail', icon: LifeBuoy },
      { to: '/mes-tickets', label: 'Mes tickets', icon: Inbox },
      { to: '/tickets', label: 'Tous les tickets', icon: TicketIcon, perm: ['ticket.view_all', 'ticket.view_own'] },
      { to: '/kanban', label: 'Kanban', icon: Columns3, perm: 'ticket.view_all' },
    ],
  },
  {
    title: 'Opérations',
    items: [
      { to: '/problemes', label: 'Problèmes', icon: CircleDot, perm: ['problem.manage', 'problem.view', 'ticket.view_all', 'change.view'] },
      { to: '/changements', label: 'Changements', icon: GitPullRequest, perm: ['change.manage', 'change.view', 'ticket.view_all'] },
      { to: '/connaissances', label: 'Connaissances', icon: BookOpen },
      { to: '/actifs', label: 'Parc informatique', icon: Boxes, perm: 'asset.view' },
      { to: '/rapports', label: 'Rapports', icon: BarChart3, perm: 'report.view' },
    ],
  },
  {
    title: 'Administration',
    items: [
      { to: '/agents', label: 'Agents', icon: Headphones, perm: ['agent.manage', 'ticket.view_all'] },
      { to: '/equipes', label: 'Équipes', icon: UsersRound, perm: 'team.manage' },
      { to: '/sla', label: 'SLA & calendriers', icon: Timer, perm: 'sla.manage' },
      { to: '/catalogue', label: 'Catalogue de services', icon: LayoutGrid, perm: ['catalog.view', 'catalog.manage'] },
      { to: '/utilisateurs', label: 'Utilisateurs', icon: Users, perm: 'user.manage' },
      { to: '/administration', label: 'Administration & audit', icon: ShieldCheck, perm: 'audit.view' },
      { to: '/parametres', label: 'Paramètres', icon: Settings },
    ],
  },
]

export default function Layout() {
  const { user, logout, hasPerm, isAgent } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const toast = useToast()
  const qc = useQueryClient()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('sidebar-collapsed') === '1')
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'))
  const [search, setSearch] = useState('')
  const [searchOpen, setSearchOpen] = useState(false)
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [notifOpen, setNotifOpen] = useState(false)
  const [userOpen, setUserOpen] = useState(false)
  const notifRef = useRef<HTMLDivElement>(null)
  const userRef = useRef<HTMLDivElement>(null)
  const searchWrapRef = useRef<HTMLDivElement>(null)
  const searchRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    setSidebarOpen(false)
    setNotifOpen(false)
    setUserOpen(false)
    setSearchOpen(false)
  }, [location.pathname])

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search.trim()), 250)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false)
      if (userRef.current && !userRef.current.contains(e.target as Node)) setUserOpen(false)
      if (searchWrapRef.current && !searchWrapRef.current.contains(e.target as Node)) setSearchOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        searchRef.current?.focus()
      }
    }
    document.addEventListener('mousedown', onClick)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onClick)
      document.removeEventListener('keydown', onKey)
    }
  }, [])

  const unread = useQuery({
    queryKey: ['notifications-unread'],
    queryFn: () => api<{ count: number }>('/notifications/unread-count/'),
    refetchInterval: 30000,
    enabled: !!user,
  })
  const notifList = useQuery({
    queryKey: ['notifications-mini'],
    queryFn: () => api<any>('/notifications/', { params: { page_size: 6 } }),
    enabled: notifOpen,
  })
  const searchResults = useQuery({
    queryKey: ['global-search', debouncedSearch],
    queryFn: () => api<any>('/search/', { params: { q: debouncedSearch } }),
    enabled: debouncedSearch.length >= 2,
    staleTime: 15000,
  })

  const toggleCollapsed = () => {
    const next = !collapsed
    setCollapsed(next)
    localStorage.setItem('sidebar-collapsed', next ? '1' : '0')
  }

  const toggleTheme = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('theme', next ? 'dark' : 'light')
  }

  const allowed = (item: NavItem) => {
    if (!item.perm) return true
    const perms = Array.isArray(item.perm) ? item.perm : [item.perm]
    return perms.some((p) => hasPerm(p))
  }

  const goToSearchResult = (url: string) => {
    setSearch('')
    setSearchOpen(false)
    navigate(url)
  }

  const onSearch = (e: React.FormEvent) => {
    e.preventDefault()
    const q = search.trim()
    if (!q) return
    const d = searchResults.data
    const first =
      d?.tickets?.[0]?.url ||
      d?.articles?.[0]?.url ||
      d?.problems?.[0]?.url ||
      d?.changes?.[0]?.url ||
      d?.assets?.[0]?.url
    if (first) {
      goToSearchResult(first)
      return
    }
    if (isAgent) navigate(`/tickets?search=${encodeURIComponent(q)}`)
    else navigate(`/connaissances?q=${encodeURIComponent(q)}`)
    setSearch('')
    setSearchOpen(false)
  }

  const openNotification = async (n: any) => {
    if (!n.is_read) {
      try {
        await api(`/notifications/${n.id}/`, { method: 'PATCH', body: { is_read: true } })
        qc.invalidateQueries({ queryKey: ['notifications-mini'] })
        qc.invalidateQueries({ queryKey: ['notifications-unread'] })
        qc.invalidateQueries({ queryKey: ['notifications'] })
      } catch { /* ignore */ }
    }
    setNotifOpen(false)
    if (n.link) navigate(n.link)
  }

  const markAllRead = async () => {
    try {
      await api('/notifications/mark-all-read/', { method: 'POST' })
      qc.invalidateQueries({ queryKey: ['notifications-mini'] })
      qc.invalidateQueries({ queryKey: ['notifications-unread'] })
      qc.invalidateQueries({ queryKey: ['notifications'] })
      toast.success('Toutes les notifications sont marquées comme lues.')
    } catch (e) {
      toast.error(e)
    }
  }

  const unreadCount = unread.data?.count || 0

  return (
    <div className="min-h-screen bg-canvas dark:bg-zinc-950">
      {/* Sidebar */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-40 flex w-[250px] flex-col bg-ink text-white transition-all duration-200 lg:translate-x-0',
          sidebarOpen ? 'translate-x-0 shadow-pop' : '-translate-x-full',
          collapsed ? 'lg:w-[72px]' : 'lg:w-[250px]',
        )}
      >
        <div className="flex h-16 items-center justify-between px-5">
          <NavLink to="/" className={cn('group flex items-center gap-2.5', collapsed && 'lg:mx-auto')}>
            <span className="relative flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded-[10px] bg-brand-500 text-white shadow-[inset_0_1px_0_rgba(255,255,255,.25)]">
              <span className="absolute inset-x-1.5 top-[9px] h-[3px] rounded-full bg-white/90" />
              <span className="absolute inset-x-1.5 top-[15px] h-[3px] w-3 rounded-full bg-white/55" />
            </span>
            <span className={cn('flex flex-col leading-none', collapsed && 'lg:hidden')}>
              <span className="text-[15px] font-semibold tracking-tight text-white">Helpdesk</span>
              <span className="mt-1 text-[9.5px] font-semibold uppercase tracking-[0.22em] text-brand-300">ITSM Suite</span>
            </span>
          </NavLink>
          <button className="rounded-lg p-1.5 text-ink-300 hover:bg-white/10 hover:text-white lg:hidden" onClick={() => setSidebarOpen(false)} aria-label="Fermer le menu">
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
          {NAV.map((section) => {
            const items = section.items.filter(allowed)
            if (!items.length) return null
            return (
              <div key={section.title}>
                <p className={cn('mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-400', collapsed && 'lg:hidden')}>{section.title}</p>
                <div className="space-y-0.5">
                  {items.map((item) => (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      title={collapsed ? item.label : undefined}
                      className={({ isActive }) => {
                        const active = isActive || (item.to === '/tickets' && location.pathname.startsWith('/tickets/') && location.pathname !== '/tickets/nouveau')
                        return cn(
                          'group relative flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors',
                          collapsed && 'lg:justify-center lg:px-0',
                          active
                            ? 'bg-white/[0.09] text-white'
                            : 'text-ink-300 hover:bg-white/[0.05] hover:text-white',
                        )
                      }}
                    >
                      {({ isActive }) => {
                        const active = isActive || (item.to === '/tickets' && location.pathname.startsWith('/tickets/') && location.pathname !== '/tickets/nouveau')
                        return (
                          <>
                            <span className={cn('absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-brand-400 transition-opacity', active ? 'opacity-100' : 'opacity-0')} />
                            <item.icon className={cn('h-[16px] w-[16px] shrink-0 transition-colors', active ? 'text-brand-300' : 'text-ink-400 group-hover:text-ink-300')} />
                            <span className={cn(collapsed && 'lg:hidden')}>{item.label}</span>
                          </>
                        )
                      }}
                    </NavLink>
                  ))}
                </div>
              </div>
            )
          })}
        </nav>

        <div className="border-t border-white/[0.07] p-3">
          <div className={cn('flex items-center gap-2.5 rounded-xl bg-white/[0.04] px-2.5 py-2', collapsed && 'lg:flex-col lg:gap-1.5 lg:px-1')}>
            <Avatar name={user?.name} className="!bg-brand-500/25 !text-brand-100 !ring-white/10" />
            <div className={cn('min-w-0 flex-1', collapsed && 'lg:hidden')}>
              <p className="truncate text-[13px] font-medium text-white">{user?.name}</p>
              <p className="truncate text-[11px] text-ink-400">{ROLE_LABELS[user?.role || ''] || user?.role}</p>
            </div>
            <button
              onClick={async () => { await logout(); navigate('/login') }}
              className="rounded-lg p-1.5 text-ink-400 transition hover:bg-white/10 hover:text-white"
              title="Se déconnecter"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
          <p className={cn('mt-2 px-1 text-[10px] text-ink-500', collapsed && 'lg:hidden')}>Helpdesk ITSM · ITIL 4 · v1.0</p>
        </div>
      </aside>

      {sidebarOpen && <div className="fixed inset-0 z-30 bg-ink/50 backdrop-blur-[2px] lg:hidden" onClick={() => setSidebarOpen(false)} />}

      {/* Main */}
      <div className={cn('flex min-h-screen flex-col transition-all duration-200', collapsed ? 'lg:pl-[72px]' : 'lg:pl-[250px]')}>
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-zinc-200/70 bg-white/85 px-3 backdrop-blur-md dark:border-zinc-800/80 dark:bg-zinc-950/80 sm:px-5">
          <button className="rounded-lg p-2 text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 lg:hidden" onClick={() => setSidebarOpen(true)} aria-label="Ouvrir le menu">
            <Menu className="h-5 w-5" />
          </button>
          <button
            className="hidden rounded-lg p-2 text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 dark:hover:text-zinc-100 lg:inline-flex"
            onClick={toggleCollapsed}
            title={collapsed ? 'Déplier le menu' : 'Replier le menu'}
            aria-label={collapsed ? 'Déplier le menu' : 'Replier le menu'}
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
          </button>

          <div className="relative hidden w-full max-w-md sm:block" ref={searchWrapRef}>
            <form onSubmit={onSearch} className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
              <input
                ref={searchRef}
                value={search}
                onFocus={() => setSearchOpen(true)}
                onChange={(e) => { setSearch(e.target.value); setSearchOpen(true) }}
                placeholder="Rechercher tickets, articles, actifs…"
                className="h-9 w-full rounded-xl border border-transparent bg-zinc-100/80 pl-9 pr-16 text-sm text-zinc-800 outline-none transition placeholder:text-zinc-400 focus:border-brand-400 focus:bg-white focus:ring-4 focus:ring-brand-500/10 dark:bg-zinc-900 dark:text-zinc-100 dark:focus:bg-zinc-900"
              />
              <span className="pointer-events-none absolute right-2.5 top-1/2 flex -translate-y-1/2 items-center gap-0.5 text-zinc-400">
                <Command className="h-3 w-3" /><span className="text-[10px] font-medium">K</span>
              </span>
            </form>
            {searchOpen && debouncedSearch.length >= 2 && (
              <div className="absolute left-0 right-0 top-full z-30 mt-1.5 max-h-[70vh] overflow-y-auto rounded-2xl border bg-white p-1.5 shadow-pop animate-fade-in dark:bg-zinc-900">
                {searchResults.isLoading && (
                  <div className="flex items-center justify-center gap-2 px-3 py-4 text-xs text-zinc-500">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" /> Recherche…
                  </div>
                )}
                {searchResults.data && searchResults.data.total === 0 && !searchResults.isLoading && (
                  <p className="px-3 py-4 text-center text-xs text-zinc-500">Aucun résultat pour « {debouncedSearch} ».</p>
                )}
                {searchResults.data && searchResults.data.total > 0 && (
                  <div className="space-y-1.5">
                    {searchResults.data.tickets?.length > 0 && (
                      <div>
                        <p className="eyebrow px-2.5 pt-1.5">Tickets</p>
                        {searchResults.data.tickets.map((t: any) => (
                          <button key={`t-${t.id}`} onClick={() => goToSearchResult(t.url)} className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition hover:bg-zinc-100 dark:hover:bg-zinc-800">
                            <TicketIcon className="h-3.5 w-3.5 shrink-0 text-brand-600 dark:text-brand-400" />
                            <span className="font-mono text-zinc-500">{t.number}</span>
                            <span className="min-w-0 flex-1 truncate">{t.title}</span>
                            <span className="shrink-0 text-[10px] text-zinc-400">{t.status}</span>
                          </button>
                        ))}
                      </div>
                    )}
                    {searchResults.data.articles?.length > 0 && (
                      <div>
                        <p className="eyebrow px-2.5 pt-1.5">Base de connaissances</p>
                        {searchResults.data.articles.map((a: any) => (
                          <button key={`a-${a.id}`} onClick={() => goToSearchResult(a.url)} className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition hover:bg-zinc-100 dark:hover:bg-zinc-800">
                            <BookOpen className="h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                            <span className="min-w-0 flex-1 truncate">{a.title}</span>
                          </button>
                        ))}
                      </div>
                    )}
                    {searchResults.data.problems?.length > 0 && (
                      <div>
                        <p className="eyebrow px-2.5 pt-1.5">Problèmes</p>
                        {searchResults.data.problems.map((x: any) => (
                          <button key={`p-${x.id}`} onClick={() => goToSearchResult(x.url)} className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition hover:bg-zinc-100 dark:hover:bg-zinc-800">
                            <CircleDot className="h-3.5 w-3.5 shrink-0 text-violet-600 dark:text-violet-400" />
                            <span className="font-mono text-zinc-500">{x.number}</span>
                            <span className="min-w-0 flex-1 truncate">{x.title}</span>
                          </button>
                        ))}
                      </div>
                    )}
                    {searchResults.data.changes?.length > 0 && (
                      <div>
                        <p className="eyebrow px-2.5 pt-1.5">Changements</p>
                        {searchResults.data.changes.map((x: any) => (
                          <button key={`c-${x.id}`} onClick={() => goToSearchResult(x.url)} className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition hover:bg-zinc-100 dark:hover:bg-zinc-800">
                            <GitPullRequest className="h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                            <span className="font-mono text-zinc-500">{x.number}</span>
                            <span className="min-w-0 flex-1 truncate">{x.title}</span>
                          </button>
                        ))}
                      </div>
                    )}
                    {searchResults.data.assets?.length > 0 && (
                      <div>
                        <p className="eyebrow px-2.5 pt-1.5">Parc informatique</p>
                        {searchResults.data.assets.map((x: any) => (
                          <button key={`as-${x.id}`} onClick={() => goToSearchResult(x.url)} className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition hover:bg-zinc-100 dark:hover:bg-zinc-800">
                            <Boxes className="h-3.5 w-3.5 shrink-0 text-sky-600 dark:text-sky-400" />
                            <span className="font-mono text-zinc-500">{x.asset_tag}</span>
                            <span className="min-w-0 flex-1 truncate">{x.name}</span>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="ml-auto flex items-center gap-1.5">
            {hasPerm('ticket.create') && (
              <button className="btn-primary btn-sm h-9" onClick={() => navigate('/tickets/nouveau')}>
                <FilePlus2 className="h-4 w-4" /> <span className="hidden sm:inline">Nouveau ticket</span>
              </button>
            )}
            <button className="flex h-9 w-9 items-center justify-center rounded-lg text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100" onClick={toggleTheme} title="Mode clair / sombre">
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <div className="relative" ref={notifRef}>
              <button className="relative flex h-9 w-9 items-center justify-center rounded-lg text-zinc-500 transition hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100" onClick={() => setNotifOpen((v) => !v)} title="Notifications">
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[9.5px] font-semibold leading-none text-white ring-2 ring-white dark:ring-zinc-950">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-[340px] overflow-hidden rounded-2xl border bg-white shadow-pop animate-fade-in dark:bg-zinc-900">
                  <div className="flex items-center justify-between border-b px-4 py-3">
                    <span className="text-sm font-semibold">Notifications</span>
                    <button className="flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline dark:text-brand-300" onClick={markAllRead}>
                      <CheckCheck className="h-3.5 w-3.5" /> Tout marquer lu
                    </button>
                  </div>
                  <div className="max-h-80 overflow-y-auto">
                    {notifList.isLoading && <p className="p-4 text-center text-sm text-zinc-500">Chargement…</p>}
                    {!notifList.isLoading && (notifList.data?.results || []).length === 0 && (
                      <p className="p-6 text-center text-sm text-zinc-500">Aucune notification.</p>
                    )}
                    {(notifList.data?.results || []).map((n: any) => (
                      <button
                        key={n.id}
                        onClick={() => openNotification(n)}
                        className={cn(
                          'flex w-full items-start gap-2.5 border-b px-4 py-3 text-left transition last:border-b-0 hover:bg-zinc-50 dark:hover:bg-zinc-800/60',
                          !n.is_read && 'bg-brand-50/50 dark:bg-brand-950/30',
                        )}
                      >
                        <span className={cn('mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full', n.is_read ? 'bg-transparent' : 'bg-brand-500')} />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[13px] font-medium">{n.title}</span>
                          <span className="line-clamp-2 block text-xs text-zinc-500 dark:text-zinc-400">{n.message}</span>
                          <span className="mt-0.5 block text-[11px] text-zinc-400">{fmtRelative(n.created_at)}</span>
                        </span>
                      </button>
                    ))}
                  </div>
                  <button className="w-full border-t px-4 py-2.5 text-center text-xs font-medium text-brand-700 transition hover:bg-zinc-50 dark:text-brand-300 dark:hover:bg-zinc-800" onClick={() => { setNotifOpen(false); navigate('/notifications') }}>
                    Voir toutes les notifications
                  </button>
                </div>
              )}
            </div>
            <div className="relative" ref={userRef}>
              <button className="flex items-center gap-1.5 rounded-lg p-1 pl-1.5 transition hover:bg-zinc-100 dark:hover:bg-zinc-800" onClick={() => setUserOpen((v) => !v)}>
                <Avatar name={user?.name} size="sm" />
                <ChevronDown className="h-3.5 w-3.5 text-zinc-400" />
              </button>
              {userOpen && (
                <div className="absolute right-0 mt-2 w-60 overflow-hidden rounded-2xl border bg-white shadow-pop animate-fade-in dark:bg-zinc-900">
                  <div className="border-b px-4 py-3">
                    <p className="truncate text-sm font-medium">{user?.name}</p>
                    <p className="truncate text-xs text-zinc-500">{user?.email}</p>
                    <p className="mt-1 inline-flex rounded-full bg-zinc-100 px-2 py-0.5 text-[10px] font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">{ROLE_LABELS[user?.role || '']}</p>
                  </div>
                  <button className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm transition hover:bg-zinc-50 dark:hover:bg-zinc-800" onClick={() => navigate('/parametres')}>
                    <Settings className="h-4 w-4 text-zinc-400" /> Mon compte & paramètres
                  </button>
                  <button
                    className="flex w-full items-center gap-2 border-t px-4 py-2.5 text-left text-sm text-red-600 transition hover:bg-red-50 dark:hover:bg-red-950/50"
                    onClick={async () => { await logout(); navigate('/login') }}
                  >
                    <LogOut className="h-4 w-4" /> Se déconnecter
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
        <footer className="px-6 pb-5 text-center text-[11px] text-zinc-400 dark:text-zinc-600">
          <span className="inline-flex items-center gap-1.5">Helpdesk ITSM · plateforme ITIL 4 <Headphones className="h-3 w-3" /> v1.0</span>
        </footer>
      </div>
    </div>
  )
}
