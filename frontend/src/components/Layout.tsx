import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Bell, BookOpen, Boxes, CheckCheck, ChevronDown, ClipboardList, Columns3, FilePlus2, Gauge, Headphones, Inbox,
  LayoutDashboard, LifeBuoy, LogOut, Menu, Moon, Search, Settings, ShieldCheck, Sun, Ticket as TicketIcon,
  Users, UsersRound, X, GitPullRequest, Timer, LayoutGrid, BarChart3, CircleDot,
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
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'))
  const [search, setSearch] = useState('')
  const [notifOpen, setNotifOpen] = useState(false)
  const [userOpen, setUserOpen] = useState(false)
  const notifRef = useRef<HTMLDivElement>(null)
  const userRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    setSidebarOpen(false)
    setNotifOpen(false)
    setUserOpen(false)
  }, [location.pathname])

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false)
      if (userRef.current && !userRef.current.contains(e.target as Node)) setUserOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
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

  const onSearch = (e: React.FormEvent) => {
    e.preventDefault()
    const q = search.trim()
    if (!q) return
    if (isAgent) navigate(`/tickets?search=${encodeURIComponent(q)}`)
    else navigate(`/connaissances?q=${encodeURIComponent(q)}`)
    setSearch('')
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

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      {/* Sidebar */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-40 flex w-60 flex-col border-r bg-white transition-transform dark:bg-zinc-900 lg:translate-x-0',
          sidebarOpen ? 'translate-x-0' : '-translate-x-full',
        )}
      >
        <div className="flex h-14 items-center justify-between border-b px-4">
          <NavLink to="/" className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600 text-white">
              <LayoutGrid className="h-4 w-4" />
            </span>
            <span className="text-[15px] font-semibold tracking-tight">Helpdesk<span className="text-brand-600">·</span>ITSM</span>
          </NavLink>
          <button className="rounded-md p-1 text-zinc-400 lg:hidden" onClick={() => setSidebarOpen(false)}>
            <X className="h-4 w-4" />
          </button>
        </div>
        <nav className="flex-1 space-y-4 overflow-y-auto px-2.5 py-4">
          {NAV.map((section) => {
            const items = section.items.filter(allowed)
            if (!items.length) return null
            return (
              <div key={section.title}>
                <p className="mb-1.5 px-2 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">{section.title}</p>
                <div className="space-y-0.5">
                  {items.map((item) => (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      className={({ isActive }) =>
                        cn(
                          'flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition',
                          isActive || (item.to === '/tickets' && location.pathname.startsWith('/tickets/') && location.pathname !== '/tickets/nouveau')
                            ? 'bg-brand-50 text-brand-700 dark:bg-brand-950 dark:text-brand-300'
                            : 'text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100',
                        )
                      }
                    >
                      <item.icon className="h-4 w-4 shrink-0" />
                      {item.label}
                    </NavLink>
                  ))}
                </div>
              </div>
            )
          })}
        </nav>
        <div className="border-t p-3">
          <div className="flex items-center gap-2.5 rounded-lg px-1.5 py-1">
            <Avatar name={user?.name} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-medium">{user?.name}</p>
              <p className="truncate text-[11px] text-zinc-500">{ROLE_LABELS[user?.role || ''] || user?.role}</p>
            </div>
          </div>
        </div>
      </aside>
      {sidebarOpen && <div className="fixed inset-0 z-30 bg-zinc-950/40 lg:hidden" onClick={() => setSidebarOpen(false)} />}

      {/* Main */}
      <div className="flex min-h-screen flex-col lg:pl-60">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b bg-white/90 px-3 backdrop-blur dark:bg-zinc-900/90 sm:px-5">
          <button className="rounded-md p-1.5 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800 lg:hidden" onClick={() => setSidebarOpen(true)}>
            <Menu className="h-5 w-5" />
          </button>
          <form onSubmit={onSearch} className="relative hidden max-w-md flex-1 sm:block">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={isAgent ? 'Rechercher un ticket (n°, titre, demandeur)…' : 'Rechercher un article…'}
              className="input h-9 pl-9"
            />
          </form>
          <div className="ml-auto flex items-center gap-1.5">
            {hasPerm('ticket.create') && (
              <button className="btn-primary btn-sm h-9" onClick={() => navigate('/tickets/nouveau')}>
                <FilePlus2 className="h-4 w-4" /> <span className="hidden sm:inline">Nouveau ticket</span>
              </button>
            )}
            <button className="btn-ghost btn-sm h-9 w-9 !px-0" onClick={toggleTheme} title="Mode clair / sombre">
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <div className="relative" ref={notifRef}>
              <button className="btn-ghost btn-sm relative h-9 w-9 !px-0" onClick={() => setNotifOpen((v) => !v)} title="Notifications">
                <Bell className="h-4 w-4" />
                {(unread.data?.count || 0) > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-semibold text-white">
                    {unread.data!.count > 9 ? '9+' : unread.data!.count}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-1.5 w-80 overflow-hidden rounded-xl border bg-white shadow-xl animate-fade-in dark:bg-zinc-900">
                  <div className="flex items-center justify-between border-b px-3.5 py-2.5">
                    <span className="text-sm font-semibold">Notifications</span>
                    <button className="flex items-center gap-1 text-xs text-brand-600 hover:underline" onClick={markAllRead}>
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
                          'flex w-full items-start gap-2.5 border-b px-3.5 py-2.5 text-left transition hover:bg-zinc-50 dark:hover:bg-zinc-800/60',
                          !n.is_read && 'bg-brand-50/60 dark:bg-brand-950/40',
                        )}
                      >
                        <span className={cn('mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full', n.is_read ? 'bg-transparent' : 'bg-brand-500')} />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[13px] font-medium">{n.title}</span>
                          <span className="line-clamp-2 block text-xs text-zinc-500">{n.message}</span>
                          <span className="mt-0.5 block text-[11px] text-zinc-400">{fmtRelative(n.created_at)}</span>
                        </span>
                      </button>
                    ))}
                  </div>
                  <button className="w-full px-3.5 py-2.5 text-center text-xs font-medium text-brand-600 hover:bg-zinc-50 dark:hover:bg-zinc-800" onClick={() => { setNotifOpen(false); navigate('/notifications') }}>
                    Voir toutes les notifications
                  </button>
                </div>
              )}
            </div>
            <div className="relative" ref={userRef}>
              <button className="flex items-center gap-1.5 rounded-lg px-1.5 py-1 hover:bg-zinc-100 dark:hover:bg-zinc-800" onClick={() => setUserOpen((v) => !v)}>
                <Avatar name={user?.name} size="sm" />
                <ChevronDown className="h-3.5 w-3.5 text-zinc-400" />
              </button>
              {userOpen && (
                <div className="absolute right-0 mt-1.5 w-56 overflow-hidden rounded-xl border bg-white shadow-xl animate-fade-in dark:bg-zinc-900">
                  <div className="border-b px-3.5 py-3">
                    <p className="truncate text-sm font-medium">{user?.name}</p>
                    <p className="truncate text-xs text-zinc-500">{user?.email}</p>
                    <p className="mt-1 text-[11px] text-zinc-400">{ROLE_LABELS[user?.role || '']}</p>
                  </div>
                  <button className="flex w-full items-center gap-2 px-3.5 py-2.5 text-left text-sm hover:bg-zinc-50 dark:hover:bg-zinc-800" onClick={() => navigate('/parametres')}>
                    <Settings className="h-4 w-4" /> Mon compte & paramètres
                  </button>
                  <button
                    className="flex w-full items-center gap-2 px-3.5 py-2.5 text-left text-sm text-red-600 hover:bg-red-50 dark:hover:bg-red-950"
                    onClick={async () => { await logout(); navigate('/login') }}
                  >
                    <LogOut className="h-4 w-4" /> Se déconnecter
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-6">
          <Outlet />
        </main>
        <footer className="border-t px-6 py-3 text-center text-[11px] text-zinc-400">
          Helpdesk ITSM · plateforme ITIL 4 · <Headphones className="inline h-3 w-3" /> v1.0
        </footer>
      </div>
    </div>
  )
}
