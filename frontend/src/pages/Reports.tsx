import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Download, FileSpreadsheet, FileText, RefreshCw } from 'lucide-react'
import { api, downloadFile } from '../lib/api'
import { useAgents, useCategories, useTeams } from '../lib/hooks'
import { useToast } from '../lib/toast'
import { ErrorState, LoadingBlock, PageHeader, StatCard } from '../components/ui'
import { PRIORITY_LABELS, STATUS_LABELS, TYPE_LABELS } from '../lib/utils'

const tooltipStyle = { backgroundColor: 'rgba(24,24,27,0.92)', border: 'none', borderRadius: 8, color: '#fff', fontSize: 12 }
const BRAND = '#1f7d78'
const PIE_COLORS = [BRAND, '#0ea5e9', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#14b8a6', '#f97316']

export default function Reports() {
  const toast = useToast()
  const teams = useTeams()
  const categories = useCategories()
  const agents = useAgents()
  const [period, setPeriod] = useState('30d')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [team, setTeam] = useState('')
  const [agent, setAgent] = useState('')
  const [priority, setPriority] = useState('')
  const [category, setCategory] = useState('')
  const [type, setType] = useState('')
  const [exporting, setExporting] = useState('')

  const params: any = {
    period: dateFrom || dateTo ? undefined : period,
    date_from: dateFrom || undefined, date_to: dateTo || undefined,
    team: team || undefined, agent: agent || undefined, priority: priority || undefined, category: category || undefined, type: type || undefined,
  }
  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['reports', params],
    queryFn: () => api<any>('/reports/dashboard/', { params }),
  })

  const doExport = async (fmt: 'csv' | 'xlsx' | 'pdf') => {
    setExporting(fmt)
    try {
      await downloadFile('/reports/export/', { ...params, export: fmt }, `rapport-tickets.${fmt}`)
      toast.success(`Export ${fmt.toUpperCase()} téléchargé.`)
    } catch (e) {
      toast.error(e)
    } finally {
      setExporting('')
    }
  }

  const k = data?.kpis
  const c = data?.charts

  return (
    <div>
      <PageHeader
        title="Rapports & statistiques"
        subtitle="Indicateurs de performance du support, respect des SLA et exports CSV, Excel et PDF."
        actions={
          <>
            <button className="btn-secondary btn-sm" onClick={() => refetch()}><RefreshCw className={`h-3.5 w-3.5 ${isFetching ? 'animate-spin' : ''}`} /> Actualiser</button>
            <button className="btn-secondary btn-sm" onClick={() => doExport('csv')} disabled={!!exporting}><Download className="h-3.5 w-3.5" /> CSV</button>
            <button className="btn-secondary btn-sm" onClick={() => doExport('xlsx')} disabled={!!exporting}><FileSpreadsheet className="h-3.5 w-3.5" /> Excel</button>
            <button className="btn-primary btn-sm" onClick={() => doExport('pdf')} disabled={!!exporting}><FileText className="h-3.5 w-3.5" /> PDF</button>
          </>
        }
      />

      <div className="card mb-5 flex flex-wrap items-end gap-3 p-3.5">
        <div>
          <span className="label">Période</span>
          <select className="input h-9 w-36" value={period} disabled={!!(dateFrom || dateTo)} onChange={(e) => setPeriod(e.target.value)}>
            <option value="7d">7 jours</option>
            <option value="30d">30 jours</option>
            <option value="90d">90 jours</option>
            <option value="365d">12 mois</option>
            <option value="all">Tout</option>
          </select>
        </div>
        <div><span className="label">Du</span><input type="date" className="input h-9 w-40" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} /></div>
        <div><span className="label">Au</span><input type="date" className="input h-9 w-40" value={dateTo} onChange={(e) => setDateTo(e.target.value)} /></div>
        <div>
          <span className="label">Équipe</span>
          <select className="input h-9 w-40" value={team} onChange={(e) => setTeam(e.target.value)}>
            <option value="">Toutes</option>
            {(teams.data || []).map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </div>
        <div>
          <span className="label">Agent</span>
          <select className="input h-9 w-44" value={agent} onChange={(e) => setAgent(e.target.value)}>
            <option value="">Tous</option>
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
          <select className="input h-9 w-40" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">Toutes</option>
            {(categories.data || []).filter((x: any) => !x.parent).map((x: any) => <option key={x.id} value={x.id}>{x.name}</option>)}
          </select>
        </div>
        <div>
          <span className="label">Type</span>
          <select className="input h-9 w-36" value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">Tous</option>
            {Object.entries(TYPE_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </div>
        <button className="btn-ghost btn-sm mb-0.5" onClick={() => { setPeriod('30d'); setDateFrom(''); setDateTo(''); setTeam(''); setAgent(''); setPriority(''); setCategory(''); setType('') }}>Réinitialiser</button>
      </div>

      {isLoading && <LoadingBlock />}
      {isError && <ErrorState message="Impossible de charger les rapports." onRetry={() => refetch()} />}

      {k && c && (
        <>
          <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
            <StatCard label="Total tickets" value={k.total} />
            <StatCard label="Ouverts" value={k.open} tone="brand" />
            <StatCard label="En cours" value={k.in_progress} tone="amber" />
            <StatCard label="Résolus" value={k.resolved} tone="green" />
            <StatCard label="Critiques" value={k.critical} tone="red" />
            <StatCard label="En retard" value={k.overdue} tone="red" />
            <StatCard label="Taux de résolution" value={`${k.resolution_rate}%`} tone="green" />
            <StatCard label="Respect des SLA" value={k.sla_compliance === null ? '—' : `${k.sla_compliance}%`} tone="brand" />
            <StatCard label="1re réponse moy." value={k.first_response_avg_minutes === null ? '—' : `${k.first_response_avg_minutes} min`} tone="blue" />
            <StatCard label="Résolution moy." value={k.resolution_avg_hours === null ? '—' : `${k.resolution_avg_hours} h`} tone="blue" />
            <StatCard label="Taux de réouverture" value={`${k.reopen_rate}%`} tone="amber" />
            <StatCard label="Satisfaction" value={k.csat_avg === null ? '—' : `${k.csat_avg} / 5`} hint={`${k.csat_count} avis`} tone="purple" />
          </div>

          <div className="mb-5 card p-4">
            <h3 className="mb-2 text-sm font-semibold">Créations / résolutions par jour</h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={c.trend} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="rc" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor={BRAND} stopOpacity={0.35} /><stop offset="95%" stopColor={BRAND} stopOpacity={0} /></linearGradient>
                    <linearGradient id="rr" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor="#10b981" stopOpacity={0.3} /><stop offset="95%" stopColor="#10b981" stopOpacity={0} /></linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" vertical={false} />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(d) => String(d).slice(5)} stroke="currentColor" className="text-zinc-400" />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Area type="monotone" dataKey="created" name="Créés" stroke={BRAND} strokeWidth={2} fill="url(#rc)" />
                  <Area type="monotone" dataKey="resolved" name="Résolus" stroke="#10b981" strokeWidth={2} fill="url(#rr)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="mb-5 grid gap-4 lg:grid-cols-2">
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Tickets par catégorie</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={c.by_category} layout="vertical" margin={{ top: 0, right: 16, left: 16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" horizontal={false} />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <YAxis type="category" dataKey="category" width={110} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Bar dataKey="count" name="Tickets" fill={BRAND} radius={[0, 4, 4, 0]} barSize={16} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Tickets par département</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={c.by_department} layout="vertical" margin={{ top: 0, right: 16, left: 16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" horizontal={false} />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <YAxis type="category" dataKey="department" width={120} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Bar dataKey="count" name="Tickets" fill="#0ea5e9" radius={[0, 4, 4, 0]} barSize={16} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="mb-5 grid gap-4 lg:grid-cols-3">
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Répartition par statut</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={c.by_status.filter((s: any) => s.count > 0)} dataKey="count" nameKey="status" innerRadius={44} outerRadius={76} paddingAngle={2} stroke="none">
                      {c.by_status.filter((s: any) => s.count > 0).map((entry: any, i: number) => <Cell key={entry.status} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} formatter={(v: any, n: any) => [v, STATUS_LABELS[n] || n]} />
                    <Legend formatter={(v) => STATUS_LABELS[v] || v} wrapperStyle={{ fontSize: 11 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Tickets par type</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={c.by_type.filter((s: any) => s.count > 0)} dataKey="count" nameKey="type" innerRadius={44} outerRadius={76} paddingAngle={2} stroke="none">
                      {c.by_type.filter((s: any) => s.count > 0).map((entry: any, i: number) => <Cell key={entry.type} fill={PIE_COLORS[(i + 2) % PIE_COLORS.length]} />)}
                    </Pie>
                    <Tooltip contentStyle={tooltipStyle} formatter={(v: any, n: any) => [v, TYPE_LABELS[n] || n]} />
                    <Legend formatter={(v) => TYPE_LABELS[v] || v} wrapperStyle={{ fontSize: 11 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Respect des SLA par priorité</h3>
              {c.sla_by_priority.map((s: any) => (
                <div key={s.priority} className="mb-3">
                  <div className="mb-1 flex justify-between text-xs"><span>{PRIORITY_LABELS[s.priority]}</span><span className="font-medium">{s.compliance === null ? '—' : `${s.compliance}%`} <span className="text-zinc-400">({s.met}/{s.total})</span></span></div>
                  <div className="h-2 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                    <div className={`h-full rounded-full ${s.compliance === null ? 'bg-zinc-300' : s.compliance >= 90 ? 'bg-emerald-500' : s.compliance >= 70 ? 'bg-amber-500' : 'bg-red-500'}`} style={{ width: `${s.compliance ?? 0}%` }} />
                  </div>
                </div>
              ))}
              <p className="mt-2 text-[11px] text-zinc-400">Tickets résolus dans le délai SLA de résolution.</p>
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Charge de travail des équipes</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={c.team_workload} margin={{ top: 0, right: 8, left: -22, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" vertical={false} />
                    <XAxis dataKey="team" tick={{ fontSize: 10 }} stroke="currentColor" className="text-zinc-400" />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="open" name="Ouverts" stackId="a" fill={BRAND} />
                    <Bar dataKey="resolved" name="Résolus" stackId="b" fill="#10b981" />
                    <Bar dataKey="overdue" name="En retard" stackId="c" fill="#ef4444" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card p-4">
              <h3 className="mb-2 text-sm font-semibold">Tickets par agent</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={c.by_agent} margin={{ top: 0, right: 8, left: -22, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-zinc-200 dark:text-zinc-800" vertical={false} />
                    <XAxis dataKey="agent" tick={{ fontSize: 10 }} stroke="currentColor" className="text-zinc-400" />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} stroke="currentColor" className="text-zinc-400" />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="open" name="Ouverts" fill={BRAND} radius={[4, 4, 0, 0]} barSize={12} />
                    <Bar dataKey="resolved" name="Résolus" fill="#10b981" radius={[4, 4, 0, 0]} barSize={12} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
