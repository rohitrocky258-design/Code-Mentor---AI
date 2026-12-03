import {
  Bell, BookOpen, Bot, ChartLine, Code2, FileClock, LayoutDashboard, ListChecks, LogOut, Menu, Settings, User, X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { learningApi, systemApi } from '../lib/api'
import { useAuth } from '../lib/auth'
import Logo from './Logo'
import { cx } from './ui'

const NAV = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/mentor', label: 'AI Code Mentor', icon: Bot },
  { to: '/editor', label: 'Code Editor', icon: Code2 },
  { to: '/problems', label: 'Practice Problems', icon: ListChecks },
  { to: '/learning-path', label: 'Learning Path', icon: BookOpen },
  { to: '/submissions', label: 'My Submissions', icon: FileClock },
  { to: '/analytics', label: 'Analytics', icon: ChartLine },
]
const ACCOUNT = [
  { to: '/profile', label: 'Profile', icon: User },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function Avatar({ name, className }) {
  const initials = (name || '?').split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase()
  return (
    <span className={cx('inline-flex size-8 shrink-0 items-center justify-center rounded-full bg-accent-soft text-xs font-semibold text-accent', className)}>
      {initials}
    </span>
  )
}

function Sidebar({ onNavigate }) {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const item = ({ to, label, icon: Icon }) => (
    <NavLink
      key={to}
      to={to}
      onClick={onNavigate}
      className={({ isActive }) => cx('flex h-9 items-center gap-3 rounded-md px-3 text-[13px] font-medium transition-colors',
        isActive ? 'bg-accent-soft text-accent' : 'text-muted hover:bg-surface-3 hover:text-fg')}
    >
      <Icon className="size-4" />{label}
    </NavLink>
  )
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-14 items-center border-b border-line px-4"><Logo to="/dashboard" /></div>
      <nav className="flex-1 space-y-0.5 overflow-y-auto p-3">
        <p className="px-3 pb-1.5 pt-1 text-[11px] font-medium uppercase tracking-wider text-subtle">Learn</p>
        {NAV.map(item)}
        <p className="px-3 pb-1.5 pt-5 text-[11px] font-medium uppercase tracking-wider text-subtle">Account</p>
        {ACCOUNT.map(item)}
        <button
          onClick={async () => { await logout(); navigate('/login') }}
          className="flex h-9 w-full items-center gap-3 rounded-md px-3 text-[13px] font-medium text-muted hover:bg-surface-3 hover:text-fg cursor-pointer"
        >
          <LogOut className="size-4" />Logout
        </button>
      </nav>
    </div>
  )
}

function Notifications() {
  const [open, setOpen] = useState(false)
  const [items, setItems] = useState(null)
  const ref = useRef(null)

  useEffect(() => {
    Promise.allSettled([systemApi.health(), learningApi.recommendations()]).then(([h, r]) => {
      const list = []
      if (h.status === 'fulfilled') {
        if (!h.value.ai_configured) list.push({ id: 'ai', title: 'AI mentor not configured', body: 'Set GROQ_API_KEY in backend/.env to enable hints and explanations.', tone: 'warning' })
        if (!h.value.sandbox_available) list.push({ id: 'sb', title: 'Code execution unavailable', body: `${h.value.sandbox}. Static analysis still works.`, tone: 'warning' })
      }
      if (r.status === 'fulfilled') {
        r.value.items.forEach((it) => list.push({ id: `rec-${it.topic}`, title: it.title, body: it.reason, to: it.problem_id ? `/mentor?problem=${it.problem_id}` : '/learning-path' }))
      }
      setItems(list)
    })
  }, [])

  useEffect(() => {
    const close = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen((o) => !o)} className="relative rounded-md p-2 text-muted hover:bg-surface-3 hover:text-fg cursor-pointer" aria-label="Notifications">
        <Bell className="size-4" />
        {items?.length > 0 && <span className="absolute right-1.5 top-1.5 size-1.5 rounded-full bg-accent" />}
      </button>
      {open && (
        <div className="absolute right-0 top-11 z-40 w-80 rounded-lg border border-line bg-surface shadow-xl">
          <div className="border-b border-line px-4 py-2.5 text-[13px] font-semibold">Notifications</div>
          <div className="max-h-96 overflow-y-auto">
            {items === null && <p className="px-4 py-6 text-center text-xs text-muted">Loading…</p>}
            {items?.length === 0 && <p className="px-4 py-6 text-center text-xs text-muted">You're all caught up.</p>}
            {items?.map((n) => {
              const inner = (
                <>
                  <p className={cx('text-[13px] font-medium', n.tone === 'warning' && 'text-warning')}>{n.title}</p>
                  <p className="mt-0.5 text-xs text-muted">{n.body}</p>
                </>
              )
              return n.to
                ? <Link key={n.id} to={n.to} onClick={() => setOpen(false)} className="block border-b border-line px-4 py-3 last:border-0 hover:bg-surface-2">{inner}</Link>
                : <div key={n.id} className="border-b border-line px-4 py-3 last:border-0">{inner}</div>
            })}
          </div>
        </div>
      )}
    </div>
  )
}

export default function AppLayout({ fullBleed = false }) {
  const { user } = useAuth()
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()
  useEffect(() => setMobileOpen(false), [location.pathname])
  const today = new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })

  return (
    <div className="flex h-full">
      <aside className="hidden w-60 shrink-0 border-r border-line bg-surface lg:block"><Sidebar /></aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative h-full w-64 border-r border-line bg-surface">
            <button className="absolute right-3 top-4 rounded p-1 text-muted cursor-pointer" onClick={() => setMobileOpen(false)} aria-label="Close menu"><X className="size-4" /></button>
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-line bg-surface px-4 lg:px-6">
          <div className="flex items-center gap-3">
            <button className="rounded-md p-2 text-muted hover:bg-surface-3 lg:hidden cursor-pointer" onClick={() => setMobileOpen(true)} aria-label="Open menu"><Menu className="size-4" /></button>
            <span className="hidden text-[13px] text-muted sm:block">{today}</span>
          </div>
          <div className="flex items-center gap-1.5">
            <Link to="/mentor" className="hidden h-8 items-center gap-1.5 rounded-md border border-line px-3 text-[13px] font-medium text-muted hover:text-fg hover:bg-surface-3 md:inline-flex">
              <Bot className="size-4" />Ask AI Mentor
            </Link>
            <Notifications />
            <Link to="/profile" className="ml-1 flex items-center gap-2 rounded-md p-1 hover:bg-surface-3">
              <Avatar name={user?.full_name} />
              <span className="hidden pr-1 text-[13px] font-medium md:block">{user?.full_name}</span>
            </Link>
          </div>
        </header>
        <main className={cx('min-h-0 flex-1', fullBleed ? 'overflow-hidden' : 'overflow-y-auto')}>
          {fullBleed ? <Outlet /> : <div className="mx-auto max-w-7xl px-4 py-6 lg:px-8 lg:py-8"><Outlet /></div>}
        </main>
      </div>
    </div>
  )
}
