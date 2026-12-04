import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import AppLayout from './components/AppLayout'
import ErrorBoundary from './components/ErrorBoundary'
import { PageLoader } from './components/ui'
import { useAuth } from './lib/auth'
import Analytics from './pages/Analytics'
import Dashboard from './pages/Dashboard'
import Landing from './pages/Landing'
import LearningPath from './pages/LearningPath'
import { Login, Register } from './pages/Auth'
import NotFound from './pages/NotFound'
import ProblemDetail from './pages/ProblemDetail'
import Problems from './pages/Problems'
import Profile from './pages/Profile'
import Settings from './pages/Settings'
import Submissions from './pages/Submissions'

// Monaco is large — load the workspace on demand.
const Workspace = lazy(() => import('./pages/Workspace'))
const SubmissionDetail = lazy(() => import('./pages/SubmissionDetail'))

function Protected({ children }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <div className="flex h-full items-center justify-center"><PageLoader label="Restoring session…" /></div>
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  return children
}

function GuestOnly({ children }) {
  const { user, loading } = useAuth()
  if (loading) return null
  return user ? <Navigate to="/dashboard" replace /> : children
}

export default function App() {
  const location = useLocation()
  return (
    <ErrorBoundary resetKey={location.pathname}>
      <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<GuestOnly><Login /></GuestOnly>} />
      <Route path="/register" element={<GuestOnly><Register /></GuestOnly>} />

      <Route element={<Protected><AppLayout /></Protected>}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/problems" element={<Problems />} />
        <Route path="/problems/:id" element={<ProblemDetail />} />
        <Route path="/learning-path" element={<LearningPath />} />
        <Route path="/submissions" element={<Submissions />} />
        <Route path="/submissions/:id" element={<Suspense fallback={<PageLoader />}><SubmissionDetail /></Suspense>} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/settings" element={<Settings />} />
      </Route>
      <Route element={<Protected><AppLayout fullBleed /></Protected>}>
        <Route path="/mentor" element={<Suspense fallback={<PageLoader label="Loading workspace…" />}><Workspace mode="mentor" /></Suspense>} />
        <Route path="/editor" element={<Suspense fallback={<PageLoader label="Loading editor…" />}><Workspace mode="editor" /></Suspense>} />
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
    </ErrorBoundary>
  )
}
