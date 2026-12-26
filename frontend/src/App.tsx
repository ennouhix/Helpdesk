import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { LoadingBlock } from './components/ui'
import { useAuth } from './lib/auth'
import Login from './pages/Login'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const Portal = lazy(() => import('./pages/Portal'))
const MyTickets = lazy(() => import('./pages/MyTickets'))
const Tickets = lazy(() => import('./pages/Tickets'))
const TicketNew = lazy(() => import('./pages/TicketNew'))
const TicketDetail = lazy(() => import('./pages/TicketDetail'))
const Kanban = lazy(() => import('./pages/Kanban'))
const Agents = lazy(() => import('./pages/Agents'))
const Teams = lazy(() => import('./pages/Teams'))
const Sla = lazy(() => import('./pages/Sla'))
const Problems = lazy(() => import('./pages/Problems'))
const Changes = lazy(() => import('./pages/Changes'))
const Knowledge = lazy(() => import('./pages/Knowledge'))
const Assets = lazy(() => import('./pages/Assets'))
const Reports = lazy(() => import('./pages/Reports'))
const Notifications = lazy(() => import('./pages/Notifications'))
const Users = lazy(() => import('./pages/Users'))
const Settings = lazy(() => import('./pages/Settings'))
const Audit = lazy(() => import('./pages/Audit'))
const Catalog = lazy(() => import('./pages/Catalog'))

function RequireAuth({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth()
  if (loading) return <LoadingBlock label="Vérification de la session…" />
  if (!user) return <Navigate to="/login" replace />
  return children
}

function RequirePerm({ perm, children }: { perm: string | string[]; children: JSX.Element }) {
  const { hasPerm, user } = useAuth()
  const perms = Array.isArray(perm) ? perm : [perm]
  if (user && !user.permissions.includes('*') && !perms.some((p) => hasPerm(p))) {
    if (user.role === 'requester') return <Navigate to="/portail" replace />
    return (
      <div className="card mx-auto max-w-md p-8 text-center">
        <p className="text-base font-semibold">Accès refusé</p>
        <p className="mt-1 text-sm text-zinc-500">Votre rôle ne permet pas d'accéder à cette page.</p>
      </div>
    )
  }
  return children
}

export default function App() {
  return (
    <Suspense fallback={<LoadingBlock />}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          element={
            <RequireAuth>
              <Layout />
            </RequireAuth>
          }
        >
          <Route path="/" element={<RequirePerm perm="report.view"><Dashboard /></RequirePerm>} />
          <Route path="/dashboard" element={<RequirePerm perm="report.view"><Dashboard /></RequirePerm>} />
          <Route path="/portail" element={<Portal />} />
          <Route path="/mes-tickets" element={<MyTickets />} />
          <Route path="/tickets" element={<Tickets />} />
          <Route path="/tickets/nouveau" element={<TicketNew />} />
          <Route path="/tickets/:id" element={<TicketDetail />} />
          <Route path="/kanban" element={<RequirePerm perm="ticket.view_all"><Kanban /></RequirePerm>} />
          <Route path="/agents" element={<RequirePerm perm={['agent.manage', 'ticket.view_all']}><Agents /></RequirePerm>} />
          <Route path="/equipes" element={<RequirePerm perm="team.manage"><Teams /></RequirePerm>} />
          <Route path="/sla" element={<RequirePerm perm="sla.manage"><Sla /></RequirePerm>} />
          <Route path="/catalogue" element={<RequirePerm perm={['catalog.view', 'catalog.manage']}><Catalog /></RequirePerm>} />
          <Route path="/problemes" element={<RequirePerm perm={['problem.manage', 'problem.view', 'ticket.view_all', 'change.view']}><Problems /></RequirePerm>} />
          <Route path="/changements" element={<RequirePerm perm={['change.manage', 'change.view', 'ticket.view_all']}><Changes /></RequirePerm>} />
          <Route path="/connaissances" element={<Knowledge />} />
          <Route path="/actifs" element={<RequirePerm perm="asset.view"><Assets /></RequirePerm>} />
          <Route path="/rapports" element={<RequirePerm perm="report.view"><Reports /></RequirePerm>} />
          <Route path="/notifications" element={<Notifications />} />
          <Route path="/utilisateurs" element={<RequirePerm perm="user.manage"><Users /></RequirePerm>} />
          <Route path="/administration" element={<RequirePerm perm="audit.view"><Audit /></RequirePerm>} />
          <Route path="/parametres" element={<Settings />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  )
}
