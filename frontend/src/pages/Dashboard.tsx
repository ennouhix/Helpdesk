import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  AlertTriangle, ArrowRight, CheckCircle2, Clock, FileCheck2, Gauge, RefreshCw, SlidersHorizontal,
  Star, Ticket, Timer, TrendingUp, Users, X,
} from 'lucide-react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useAgents, useCategories, useDepartments, useTeams } from '../lib/hooks'
import { ErrorState, LoadingBlock, PageHeader, PriorityBadge, ProgressBar, StatCard, StatusBadge } from '../components/ui'
import { PRIORITY_LABELS } from '../lib/utils'

const BRAND = '#1f7d78'
const EMERALD = '#10b981'
const AMBER = '#f59e0b'
const RED = '#ef4444'
const SKY = '#0ea5e9'
const VIOLET = '#8b5cf6'

const PRIORITY_COLORS: Record<string, string> = { low: '#a8a29e', normal: SKY, high: AMBER, critical: RED }

const PERIODS: { value: string; label: string }[] = [
  { value: '7d', label: '7 jours' },
  { value: '30d', label: '30 jours' },
  { value: '90d', label: '90 jours' },
  { value: '365d', label: '12 mois' },
  { value: 'all', label: 'Tout' },
]

const tooltipStyle = {
  backgroundColor: 'rgba(13,31,30,0.94)',
  border: 'none',
  borderRadius: 10,
  color: '#fff',
  fontSize: 12,
  boxShadow: '0 12px 30px -8px rgba(0,0,0,.35)',
}

function ChartCard({
  title, hint, children, className,
}: {
  title: string
  hint?: string
  children: React.ReactNode
  className?: string
}) {
  return (
    <div className={`card p-4 sm:p-5 ${className || ''}`}>
      <div className="mb-3 flex items-baseline justify-between gap-2">
        <h3 className="text-[13.5px] font-semibold text-zinc-900 dark:text-zinc-100">{title}</h3>
        {hint && <span className="text-[11px] text-zinc-400 dark:text-zinc-500">{hint}</span>}
      </div>
      {children}
    </div>
  )
}

export default function Dashboard() {
  const { user } = useAuth()
  const [period, setPeriod] = useState('30d')
  const [team, setTeam] = useState('')
  const [agent, setAgent] = useState('')
  const [priority, setPriority] = useState('')
  const [category, setCategory] = useState('')
  const [department, setDepartment] = useState('')
  const teams = useTeams()
  const categories = useCategories()
  const agents = useAgents()
  const departments = useDepartments()

  const params = {
    period,
    team: team || undefined,
    agent: agent || undefined,
    priority: priority || undefined,
    category: category || undefined,
    department: department || undefined,
  }
  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ['dashboard', params],
    queryFn: () => api<any>('/reports/dashboard/', { params }),
  })

  const k = data?.kpis
  const charts = data?.charts
  const hasFilters = !!(team || agent || priority || category || department || period !== '30d')
  const reset = () => { setPeriod('30d'); setTeam(''); setAgent(''); setPriority(''); setCategory(''); setDepartment('') }

  const priorityData = (charts?.by_priority || []).filter((p: any) => p.count > 0)

  return (
    <div>
      <PageHeader
        title={`Bonjour, ${user?.first_name || user?.name?.split(' ')[0] || ''}`}
        subtitle="Vue d'ensemble de l'activité support et des engagements de service."
        actions={
          <>
            <button className="btn-secondary btn-sm h-9" onClick={() => refetch()} title="Rafraîchir">
              <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? 'animate-spin' : ''}`} /> Actualiser
            </button>
            <Link to="/rapports" className="btn-primary btn-sm h-9">
              Rapports détaillés <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </>
        }
      />

      {/* Barre de filtres */}
      <div className="card mb-5 p-3 sm:p-3.5">
        <div className="flex flex-wrap items-end gap-2.5">
          <div className="min-w-0">
            <span className="label">Période</span>
            <div className="flex flex-wrap gap-0.5 rounded-xl border bg-zinc-50/70 p-1 dark:bg-zinc-800/40">
              {PERIODS.map((p) => (
                <button
                  key={p.value}
                  onClick={() => setPeriod(p.value)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                    period === p.value
                      ? 'bg-white text-brand-800 shadow-xs dark:bg-zinc-900 dark:text-brand-300'
                      : 'text-zinc-500 hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-200'
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
          <div>
            <span className="label">Équipe</span>
            <select className="input h-9 w-44" value={team} onChange={(e) => setTeam(e.target.value)}>
              <option value="">Toutes les équipes</option>
              {(teams.data || []).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Agent</span>
            <select className="input h-9 w-44" value={agent} onChange={(e) => setAgent(e.target.value)}>
              <option value="">Tous les agents</option>
              {(agents.data || []).map((a: any) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Priorité</span>
            <select className="input h-9 w-32" value={priority} onChange={(e) => setPriority(e.target.value)}>
              <option value="">Toutes</option>
              {Object.entries(PRIORITY_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Catégorie</span>
            <select className="input h-9 w-44" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">Toutes</option>
              {(categories.data || []).filter((c: any) => !c.parent).map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div>
            <span className="label">Département</span>
            <select className="input h-9 w-44" value={department} onChange={(e) => setDepartment(e.target.value)}>
              <option value="">Tous</option>
              {(departments.data || []).map((d: any) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
          {hasFilters && (
            <button className="btn-ghost btn-sm mb-0.5 h-9" onClick={reset}>
              <X className="h-3.5 w-3.5" /> Réinitialiser
            </button>
          )}
          <span className="mb-2 ml-auto hidden items-center gap-1.5 text-[11px] text-zinc-400 xl:flex">
            <SlidersHorizontal className="h-3 w-3" /> Données filtrées en temps réel
          </span>
        </div>
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message={(error as any)?.message || 'Impossible de charger le tableau de bord.'} onRetry={() => refetch()} />}

      {k && charts && (
        <>
          {/* KPI principaux */}
          <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard label="Tickets (période)" value={k.total} hint={`${k.open} ouverts actuellement`} icon={<Ticket className="h-4 w-4" />} />
            <StatCard label="En cours" value={k.in_progress} hint={`${k.pending} en attente · ${k.new} nouveaux · backlog ${k.backlog ?? k.open}`} icon={<Clock className="h-4 w-4" />} tone="amber" />
            <StatCard label="Résolus / fermés" value={k.resolved + k.closed} hint={`Taux de résolution ${k.resolution_rate}%`} icon={<CheckCircle2 className="h-4 w-4" />} tone="green" />
            <StatCard label="Critiques" value={k.critical} hint={`${k.critical_open} critiques ouverts`} icon={<AlertTriangle className="h-4 w-4" />} tone="red" />
          </div>

          {/* KPI qualité de service */}
          <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard label="En retard / SLA dépassé" value={k.overdue} hint={`${k.sla_breached_total} tickets avec SLA dépassé`} icon={<Timer className="h-4 w-4" />} tone="red" />
            <StatCard label="Respect des SLA" value={k.sla_compliance === null ? '—' : `${k.sla_compliance}%`} hint="tickets résolus dans les délais" icon={<FileCheck2 className="h-4 w-4" />} tone="brand" />
            <StatCard label="MTTA · 1re réponse" value={k.first_response_avg_minutes === null ? '—' : `${k.first_response_avg_minutes} min`} hint={k.resolution_avg_hours !== null ? `MTTR (résolution moy.) ${k.resolution_avg_hours} h` : undefined} icon={<Gauge className="h-4 w-4" />} tone="blue" />
            <StatCard label="Satisfaction" value={k.csat_avg === null ? '—' : `${k.csat_avg} / 5`} hint={`${k.csat_count} avis · FCR ${k.fcr_rate ?? 0}% · réouverture ${k.reopen_rate}%`} icon={<Star className="h-4 w-4" />} tone="purple" />
          </div>

          <div className="mb-4 grid gap-4 lg:grid-cols-3">
            <ChartCard title="Créations et résolutions" hint="par jour" className="lg:col-span-2">
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={charts.trend} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                    <defs>
                      <linearGradient id="gCreated" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor={BRAND} stopOpacity={0.28} />
                        <stop offset="95%" stopColor={BRAND} stopOpacity={0} />
                      </linearGradient>
                      <linearGradient id="gResolved" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor={EMERALD} stopOpacity={0.26} />
                        <stop offset="95%" stopColor={EMERALD} stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" vertical={false} />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(d) => String(d).slice(5)} stroke="currentColor" className="text-zinc-400" tickLine={false} axisLine={false} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={tooltipStyle} labelFormatter={(d) => `Le ${d}`} />
                    <Legend wrapperStyle={{ fontSize: 12 }} iconType="circle" iconSize={8} />
                    <Area type="monotone" dataKey="created" name="Créés" stroke={BRAND} strokeWidth={2} fill="url(#gCreated)" />
                    <Area type="monotone" dataKey="resolved" name="Résolus" stroke={EMERALD} strokeWidth={2} fill="url(#gResolved)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Répartition par priorité">
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={priorityData}
                      dataKey="count"
                      nameKey="priority"
                      innerRadius={54}
                      outerRadius={82}
                      paddingAngle={2}
                      stroke="none"
                    >
                      {priorityData.map((entry: any) => (
                        <Cell key={entry.priority} fill={PRIORITY_COLORS[entry.priority] || BRAND} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} formatter={(value: any, name: any) => [value, PRIORITY_LABELS[name] || name]} />
                    <Legend formatter={(v) => PRIORITY_LABELS[v] || v} wrapperStyle={{ fontSize: 12 }} iconType="circle" iconSize={8} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>

          <div className="mb-4 grid gap-4 lg:grid-cols-3">
            <ChartCard title="Tickets par catégorie">
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts.by_category} layout="vertical" margin={{ top: 0, right: 12, left: 12, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" horizontal={false} />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" tickLine={false} axisLine={false} />
                    <YAxis type="category" dataKey="category" width={110} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={tooltipStyle} cursor={{ fill: 'rgba(31,125,120,0.06)' }} />
                    <Bar dataKey="count" name="Tickets" fill={BRAND} radius={[0, 5, 5, 0]} barSize={14} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Charge des équipes">
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts.team_workload} margin={{ top: 0, right: 8, left: -22, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" vertical={false} />
                    <XAxis dataKey="team" tick={{ fontSize: 10 }} stroke="currentColor" className="text-zinc-400" tickLine={false} axisLine={false} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={tooltipStyle} cursor={{ fill: 'rgba(31,125,120,0.06)' }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} iconType="circle" iconSize={7} />
                    <Bar dataKey="open" name="Ouverts" fill={BRAND} radius={[4, 4, 0, 0]} barSize={12} />
                    <Bar dataKey="resolved" name="Résolus" fill={EMERALD} radius={[4, 4, 0, 0]} barSize={12} />
                    <Bar dataKey="overdue" name="En retard" fill={RED} radius={[4, 4, 0, 0]} barSize={12} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard title="Activité par agent">
              <div className="flex h-60 flex-col">
                {charts.by_agent.length === 0 && <p className="py-8 text-center text-sm text-zinc-500">Aucun ticket affecté sur la période.</p>}
                <div className="max-h-60 flex-1 space-y-1.5 overflow-y-auto pr-1">
                  {charts.by_agent.map((a: any) => (
                    <div key={a.agent_id} className="flex items-center justify-between gap-2 rounded-xl border border-zinc-200/70 px-3 py-2 text-sm dark:border-zinc-800">
                      <span className="flex min-w-0 items-center gap-2">
                        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-50 text-[10px] font-semibold text-brand-700 dark:bg-brand-950 dark:text-brand-300">
                          {String(a.agent || '?').split(' ').map((p: string) => p[0]).slice(0, 2).join('').toUpperCase()}
                        </span>
                        <span className="truncate text-[13px] font-medium">{a.agent}</span>
                      </span>
                      <span className="flex shrink-0 items-center gap-1.5 text-[11px]">
                        <span className="rounded-full bg-brand-50 px-2 py-0.5 font-medium text-brand-700 dark:bg-brand-950 dark:text-brand-300">{a.open} ouv.</span>
                        <span className="rounded-full bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">{a.resolved} rés.</span>
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </ChartCard>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <ChartCard title="Répartition par statut">
              <div className="space-y-2.5">
                {charts.by_status.map((s: any) => (
                  <div key={s.status} className="flex items-center justify-between text-sm">
                    <StatusBadge status={s.status} />
                    <span className="text-[13px] font-semibold tabular-nums">{s.count}</span>
                  </div>
                ))}
                {charts.by_status.length === 0 && <p className="text-sm text-zinc-500">Aucune donnée.</p>}
              </div>
            </ChartCard>

            <ChartCard title="Respect des SLA par priorité" hint="résolus dans les délais">
              <div className="space-y-3">
                {charts.sla_by_priority.map((s: any) => (
                  <div key={s.priority}>
                    <div className="mb-1.5 flex items-center justify-between text-xs">
                      <span className="flex items-center gap-1.5"><PriorityBadge priority={s.priority} /> <span className="text-zinc-400">{s.met}/{s.total}</span></span>
                      <span className="font-semibold tabular-nums">{s.compliance === null ? '—' : `${s.compliance}%`}</span>
                    </div>
                    <ProgressBar
                      value={s.compliance}
                      tone={s.compliance === null ? 'neutral' : s.compliance >= 90 ? 'green' : s.compliance >= 70 ? 'amber' : 'red'}
                    />
                  </div>
                ))}
                {charts.sla_by_priority.length === 0 && <p className="text-sm text-zinc-500">Aucune donnée SLA.</p>}
              </div>
            </ChartCard>

            <ChartCard title="Autres modules">
              <div className="grid grid-cols-2 gap-2 text-sm">
                {[
                  { to: '/problemes', value: data.counts.problems, label: 'Problèmes' },
                  { to: '/changements', value: data.counts.changes, label: 'Changements' },
                  { to: '/connaissances', value: data.counts.articles, label: 'Articles publiés' },
                  { to: '/actifs', value: data.counts.assets, label: 'Actifs IT' },
                ].map((m) => (
                  <Link key={m.to} to={m.to} className="group rounded-xl border border-zinc-200/80 p-3 transition hover:border-brand-300 hover:bg-brand-50/40 dark:border-zinc-800 dark:hover:border-brand-800 dark:hover:bg-brand-950/20">
                    <p className="text-xl font-semibold tracking-tight tabular-nums">{m.value}</p>
                    <p className="mt-0.5 text-xs text-zinc-500">{m.label}</p>
                  </Link>
                ))}
              </div>
              <p className="mt-3 flex items-center gap-1.5 text-[11px] text-zinc-400">
                <TrendingUp className="h-3 w-3" /> {data.counts?.users !== undefined ? `${data.counts.users} utilisateurs actifs · ` : ''}
                <Users className="h-3 w-3" /> vue consolidée
              </p>
            </ChartCard>
          </div>
        </>
      )}
    </div>
  )
}
