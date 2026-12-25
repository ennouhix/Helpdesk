import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  AlertTriangle, ArrowRight, CheckCircle2, Clock, FileCheck2, Gauge, RefreshCw, Star, Ticket, Timer, TrendingUp, Users,
} from 'lucide-react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useCategories, useTeams } from '../lib/hooks'
import { ErrorState, LoadingBlock, PageHeader, PriorityBadge, StatCard, StatusBadge } from '../components/ui'
import { PRIORITY_LABELS, STATUS_LABELS } from '../lib/utils'

const COLORS = ['#6366f1', '#f59e0b', '#10b981', '#ef4444', '#0ea5e9', '#a855f7']

const tooltipStyle = {
  backgroundColor: 'rgba(24,24,27,0.92)',
  border: 'none',
  borderRadius: 8,
  color: '#fff',
  fontSize: 12,
}

export default function Dashboard() {
  const { user } = useAuth()
  const [period, setPeriod] = useState('30d')
  const [team, setTeam] = useState('')
  const [priority, setPriority] = useState('')
  const [category, setCategory] = useState('')
  const teams = useTeams()
  const categories = useCategories()

  const params = { period, team: team || undefined, priority: priority || undefined, category: category || undefined }
  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ['dashboard', params],
    queryFn: () => api<any>('/reports/dashboard/', { params }),
  })

  const k = data?.kpis
  const charts = data?.charts

  return (
    <div>
      <PageHeader
        title={`Bonjour, ${user?.first_name || user?.name?.split(' ')[0] || ''} 👋`}
        subtitle="Vue d'ensemble de l'activité support et des engagements de service."
        actions={
          <>
            <button className="btn-secondary btn-sm" onClick={() => refetch()} title="Rafraîchir">
              <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? 'animate-spin' : ''}`} /> Actualiser
            </button>
            <Link to="/rapports" className="btn-primary btn-sm">
              Rapports détaillés <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </>
        }
      />

      <div className="card mb-5 flex flex-wrap items-end gap-3 p-3.5">
        <div>
          <span className="label">Période</span>
          <select className="input h-9 w-36" value={period} onChange={(e) => setPeriod(e.target.value)}>
            <option value="7d">7 derniers jours</option>
            <option value="30d">30 derniers jours</option>
            <option value="90d">90 derniers jours</option>
            <option value="365d">12 mois</option>
            <option value="all">Tout l'historique</option>
          </select>
        </div>
        <div>
          <span className="label">Équipe</span>
          <select className="input h-9 w-44" value={team} onChange={(e) => setTeam(e.target.value)}>
            <option value="">Toutes les équipes</option>
            {(teams.data || []).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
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
        {(team || priority || category) && (
          <button className="btn-ghost btn-sm mb-0.5" onClick={() => { setTeam(''); setPriority(''); setCategory('') }}>Réinitialiser</button>
        )}
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message={(error as any)?.message || 'Impossible de charger le tableau de bord.'} onRetry={() => refetch()} />}

      {k && charts && (
        <>
          <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-4">
            <StatCard label="Tickets (période)" value={k.total} hint={`${k.open} ouverts actuellement`} icon={<Ticket className="h-4 w-4" />} />
            <StatCard label="En cours" value={k.in_progress} hint={`${k.pending} en attente · ${k.new} nouveaux`} icon={<Clock className="h-4 w-4" />} tone="amber" />
            <StatCard label="Résolus / fermés" value={k.resolved + k.closed} hint={`Taux de résolution ${k.resolution_rate}%`} icon={<CheckCircle2 className="h-4 w-4" />} tone="green" />
            <StatCard label="Critiques" value={k.critical} hint={`${k.critical_open} critiques ouverts`} icon={<AlertTriangle className="h-4 w-4" />} tone="red" />
            <StatCard label="En retard / SLA dépassé" value={k.overdue} hint={`${k.sla_breached_total} tickets avec SLA dépassé`} icon={<Timer className="h-4 w-4" />} tone="red" />
            <StatCard label="Respect des SLA" value={k.sla_compliance === null ? '—' : `${k.sla_compliance}%`} hint="tickets résolus dans les délais" icon={<FileCheck2 className="h-4 w-4" />} tone="brand" />
            <StatCard label="Temps moyen 1re réponse" value={k.first_response_avg_minutes === null ? '—' : `${k.first_response_avg_minutes} min`} hint={k.resolution_avg_hours !== null ? `Résolution moy. ${k.resolution_avg_hours} h` : undefined} icon={<Gauge className="h-4 w-4" />} tone="blue" />
            <StatCard label="Satisfaction" value={k.csat_avg === null ? '—' : `${k.csat_avg} / 5`} hint={`${k.csat_count} avis · réouverture ${k.reopen_rate}%`} icon={<Star className="h-4 w-4" />} tone="purple" />
          </div>

          <div className="mb-5 grid gap-4 lg:grid-cols-3">
            <div className="card p-4 lg:col-span-2">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-sm font-semibold">Créations et résolutions</h3>
                <span className="text-xs text-zinc-400">par jour</span>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={charts.trend} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                    <defs>
                      <linearGradient id="gCreated" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                      </linearGradient>
                      <linearGradient id="gResolved" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" vertical={false} />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(d) => String(d).slice(5)} stroke="currentColor" className="text-zinc-400" />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <Tooltip contentStyle={tooltipStyle} labelFormatter={(d) => `Le ${d}`} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Area type="monotone" dataKey="created" name="Créés" stroke="#6366f1" strokeWidth={2} fill="url(#gCreated)" />
                    <Area type="monotone" dataKey="resolved" name="Résolus" stroke="#10b981" strokeWidth={2} fill="url(#gResolved)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Répartition par priorité</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={charts.by_priority.filter((p: any) => p.count > 0)}
                      dataKey="count"
                      nameKey="priority"
                      innerRadius={52}
                      outerRadius={82}
                      paddingAngle={2}
                      stroke="none"
                    >
                      {charts.by_priority.filter((p: any) => p.count > 0).map((entry: any, i: number) => {
                        const tone: Record<string, string> = { low: '#a1a1aa', normal: '#0ea5e9', high: '#f59e0b', critical: '#ef4444' }
                        return <Cell key={entry.priority} fill={tone[entry.priority] || COLORS[i % COLORS.length]} />
                      })}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} formatter={(value: any, name: any) => [value, PRIORITY_LABELS[name] || name]} />
                    <Legend formatter={(v) => PRIORITY_LABELS[v] || v} wrapperStyle={{ fontSize: 12 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="mb-5 grid gap-4 lg:grid-cols-3">
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Tickets par catégorie</h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts.by_category} layout="vertical" margin={{ top: 0, right: 12, left: 12, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" horizontal={false} />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <YAxis type="category" dataKey="category" width={110} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Bar dataKey="count" name="Tickets" fill="#6366f1" radius={[0, 4, 4, 0]} barSize={16} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Charge des équipes</h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts.team_workload} margin={{ top: 0, right: 8, left: -22, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" vertical={false} />
                    <XAxis dataKey="team" tick={{ fontSize: 10 }} stroke="currentColor" className="text-zinc-400" />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="open" name="Ouverts" fill="#6366f1" radius={[4, 4, 0, 0]} barSize={14} />
                    <Bar dataKey="resolved" name="Résolus" fill="#10b981" radius={[4, 4, 0, 0]} barSize={14} />
                    <Bar dataKey="overdue" name="En retard" fill="#ef4444" radius={[4, 4, 0, 0]} barSize={14} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-4">
              <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold"><Users className="h-4 w-4" /> Activité par agent</h3>
              {charts.by_agent.length === 0 && <p className="py-8 text-center text-sm text-zinc-500">Aucun ticket affecté sur la période.</p>}
              <div className="max-h-60 space-y-2 overflow-y-auto pr-1">
                {charts.by_agent.map((a: any) => (
                  <div key={a.agent_id} className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-sm">
                    <span className="truncate font-medium">{a.agent}</span>
                    <span className="flex shrink-0 items-center gap-1.5 text-xs text-zinc-500">
                      <span className="rounded-full bg-brand-50 px-2 py-0.5 font-medium text-brand-700 dark:bg-brand-950 dark:text-brand-300">{a.open} ouv.</span>
                      <span className="rounded-full bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">{a.resolved} rés.</span>
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <div className="card p-4">
              <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold"><TrendingUp className="h-4 w-4" /> Répartition par statut</h3>
              <div className="space-y-2">
                {charts.by_status.map((s: any) => (
                  <div key={s.status} className="flex items-center justify-between text-sm">
                    <StatusBadge status={s.status} />
                    <span className="font-medium">{s.count}</span>
                  </div>
                ))}
                {charts.by_status.length === 0 && <p className="text-sm text-zinc-500">Aucune donnée.</p>}
              </div>
            </div>
            <div className="card p-4">
              <h3 className="mb-3 text-sm font-semibold">Respect des SLA par priorité</h3>
              <div className="space-y-2.5">
                {charts.sla_by_priority.map((s: any) => (
                  <div key={s.priority}>
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="flex items-center gap-1.5"><PriorityBadge priority={s.priority} /> <span className="text-zinc-400">{s.met}/{s.total}</span></span>
                      <span className="font-medium">{s.compliance === null ? '—' : `${s.compliance}%`}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                      <div
                        className={`h-full rounded-full ${s.compliance === null ? 'bg-zinc-300' : s.compliance >= 90 ? 'bg-emerald-500' : s.compliance >= 70 ? 'bg-amber-500' : 'bg-red-500'}`}
                        style={{ width: `${s.compliance ?? 0}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
            <div className="card p-4">
              <h3 className="mb-3 text-sm font-semibold">Autres modules</h3>
              <div className="grid grid-cols-2 gap-2 text-sm">
                <Link to="/problemes" className="rounded-lg border p-3 transition hover:border-brand-300 hover:bg-brand-50/50 dark:hover:bg-brand-950/30">
                  <p className="text-xl font-semibold">{data.counts.problems}</p>
                  <p className="text-xs text-zinc-500">Problèmes</p>
                </Link>
                <Link to="/changements" className="rounded-lg border p-3 transition hover:border-brand-300 hover:bg-brand-50/50 dark:hover:bg-brand-950/30">
                  <p className="text-xl font-semibold">{data.counts.changes}</p>
                  <p className="text-xs text-zinc-500">Changements</p>
                </Link>
                <Link to="/connaissances" className="rounded-lg border p-3 transition hover:border-brand-300 hover:bg-brand-50/50 dark:hover:bg-brand-950/30">
                  <p className="text-xl font-semibold">{data.counts.articles}</p>
                  <p className="text-xs text-zinc-500">Articles publiés</p>
                </Link>
                <Link to="/actifs" className="rounded-lg border p-3 transition hover:border-brand-300 hover:bg-brand-50/50 dark:hover:bg-brand-950/30">
                  <p className="text-xl font-semibold">{data.counts.assets}</p>
                  <p className="text-xs text-zinc-500">Actifs IT</p>
                </Link>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
