import {
  ArrowRight, Bot, Bug, ChartLine, CheckCircle2, Code2, Compass, GraduationCap, Lightbulb, ListChecks, Menu, Play,
  ShieldCheck, Target, X,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import Logo from '../components/Logo'
import { useAuth } from '../lib/auth'

const FEATURES = [
  { icon: Lightbulb, title: 'Progressive AI Hints', body: 'Three hint levels — a gentle nudge, guided direction, then detailed guidance. The full solution only appears when you explicitly ask for it.' },
  { icon: Bug, title: 'Intelligent Debugging', body: 'Real compiler, linter and sandbox output goes to the mentor first. It explains actual errors with line numbers, and labels its own guesses as suggestions.' },
  { icon: Compass, title: 'Personalized Learning', body: 'Mastery is computed from your real submissions, so recommendations point at the topics you actually find hard.' },
  { icon: Code2, title: 'Interactive Code Editor', body: 'A Monaco-powered IDE with Python, JavaScript, C, C++ and Java, inline error markers, and test cases.' },
  { icon: ListChecks, title: 'Smart Practice', body: '36 problems across 19 topics, from variables to sliding windows, each with sample and hidden tests.' },
  { icon: ChartLine, title: 'Learning Analytics', body: 'Track solved problems, topic accuracy, test pass rate and your daily coding streak over time.' },
]

const STEPS = [
  { title: 'Write your code', body: 'Pick a problem or code freely in the editor.' },
  { title: 'Get intelligent feedback', body: 'Run tests in a secure sandbox and see real diagnostics.' },
  { title: 'Learn from progressive hints', body: 'Ask for a nudge, then go deeper only if you need to.' },
  { title: 'Improve through practice', body: 'Your weakest topics are surfaced as next steps.' },
  { title: 'Track your growth', body: 'Watch mastery and streaks grow on your dashboard.' },
]

function WorkspacePreview() {
  const code = [
    ['1', <><span className="text-[#c792ea]">def</span> <span className="text-[#82aaff]">is_palindrome</span>(s):</>],
    ['2', <>    cleaned = [c.lower() <span className="text-[#c792ea]">for</span> c <span className="text-[#c792ea]">in</span> s <span className="text-[#c792ea]">if</span> c.isalnum()]</>],
    ['3', <>    <span className="text-[#c792ea]">for</span> i <span className="text-[#c792ea]">in</span> <span className="text-[#82aaff]">range</span>(<span className="text-[#82aaff]">len</span>(cleaned)):</>],
    ['4', <>        <span className="text-[#c792ea]">if</span> cleaned[i] != cleaned[<span className="underline decoration-wavy decoration-[#e5605d] underline-offset-4">len(cleaned) - i</span>]:</>],
    ['5', <>            <span className="text-[#c792ea]">return</span> <span className="text-[#f78c6c]">False</span></>],
    ['6', <>    <span className="text-[#c792ea]">return</span> <span className="text-[#f78c6c]">True</span></>],
  ]
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-2xl shadow-black/30">
      <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
        <div className="flex items-center gap-2 text-xs text-muted">
          <span className="flex gap-1.5"><i className="size-2.5 rounded-full bg-surface-3" /><i className="size-2.5 rounded-full bg-surface-3" /><i className="size-2.5 rounded-full bg-surface-3" /></span>
          <span className="ml-2 font-medium text-fg">Check for Palindrome</span><span className="rounded bg-success-soft px-1.5 text-[10px] text-success">Easy</span>
        </div>
        <span className="flex items-center gap-1 rounded bg-accent px-2 py-1 text-[11px] font-medium text-white"><Play className="size-3" />Run Tests</span>
      </div>
      <div className="grid md:grid-cols-[1fr_280px]">
        <div className="border-line md:border-r">
          <pre className="px-0 py-3 font-mono text-[12px] leading-6 text-[#d6deeb]" style={{ background: '#0b0f15' }}>
            {code.map(([n, c]) => (
              <div key={n} className={n === '4' ? 'bg-[#e5605d]/10' : ''}><span className="inline-block w-10 select-none pr-3 text-right text-[#4b5566]">{n}</span>{c}</div>
            ))}
          </pre>
          <div className="border-t border-line px-4 py-2.5 font-mono text-[11px]">
            <span className="text-danger">IndexError: list index out of range</span>
            <span className="text-subtle"> · line 4 · runtime (sandbox)</span>
          </div>
        </div>
        <div className="hidden flex-col gap-2.5 p-3.5 text-[12px] md:flex">
          <div className="flex items-center justify-between text-[11px] text-muted">
            <span className="flex items-center gap-1.5 font-medium text-fg"><Bot className="size-3.5 text-accent" />AI Mentor</span>
            <span className="flex items-center gap-1">Hint <i className="h-1 w-3 rounded bg-accent" /><i className="h-1 w-3 rounded bg-accent" /><i className="h-1 w-3 rounded bg-surface-3" /></span>
          </div>
          <div className="self-end rounded-md bg-accent-soft px-2.5 py-1.5 text-fg">➡️ Next Hint</div>
          <div className="rounded-md border border-line bg-surface-2 p-2.5 leading-relaxed text-muted">
            <p className="mb-1 font-medium text-fg">Level 2 · Guided direction</p>
            Look at the index on <span className="font-mono text-fg">line 4</span>. When <span className="font-mono text-fg">i = 0</span>, which position are you reading? Remember Python lists start at 0, so the last index is <span className="font-mono text-fg">len - 1</span>.
          </div>
          <p className="text-[11px] text-subtle">Try fixing it, then run the tests again.</p>
        </div>
      </div>
    </div>
  )
}

export default function Landing() {
  const { user } = useAuth()
  const [menu, setMenu] = useState(false)
  const links = [['Home', '#top'], ['Features', '#features'], ['How It Works', '#how'], ['Practice', '/problems'], ['About', '#about']]
  const start = user ? '/dashboard' : '/register'

  return (
    <div id="top" className="min-h-full bg-bg">
      <header className="sticky top-0 z-30 border-b border-line bg-bg/85 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5">
          <Logo />
          <nav className="hidden items-center gap-7 text-[13px] text-muted md:flex">
            {links.map(([l, h]) => h.startsWith('#')
              ? <a key={l} href={h} className="hover:text-fg">{l}</a>
              : <Link key={l} to={user ? h : '/login'} className="hover:text-fg">{l}</Link>)}
          </nav>
          <div className="hidden items-center gap-2 md:flex">
            {user ? (
              <Link to="/dashboard" className="inline-flex h-9 items-center rounded-md bg-accent px-4 text-[13px] font-medium text-white hover:bg-accent-hover">Open Dashboard</Link>
            ) : (
              <>
                <Link to="/login" className="inline-flex h-9 items-center rounded-md px-3 text-[13px] font-medium text-muted hover:text-fg">Login</Link>
                <Link to="/register" className="inline-flex h-9 items-center rounded-md bg-accent px-4 text-[13px] font-medium text-white hover:bg-accent-hover">Get Started</Link>
              </>
            )}
          </div>
          <button className="rounded p-2 text-muted md:hidden cursor-pointer" onClick={() => setMenu((m) => !m)} aria-label="Menu">{menu ? <X className="size-5" /> : <Menu className="size-5" />}</button>
        </div>
        {menu && (
          <div className="border-t border-line px-5 py-3 md:hidden">
            {links.map(([l, h]) => h.startsWith('#')
              ? <a key={l} href={h} onClick={() => setMenu(false)} className="block py-2 text-sm text-muted">{l}</a>
              : <Link key={l} to={user ? h : '/login'} className="block py-2 text-sm text-muted">{l}</Link>)}
            <div className="mt-2 flex gap-2">
              <Link to="/login" className="flex-1 rounded-md border border-line py-2 text-center text-sm">Login</Link>
              <Link to={start} className="flex-1 rounded-md bg-accent py-2 text-center text-sm text-white">Get Started</Link>
            </div>
          </div>
        )}
      </header>

      {/* Hero */}
      <section className="mx-auto max-w-6xl px-5 pb-20 pt-16 md:pt-24">
        <div className="mx-auto max-w-3xl text-center">
          <p className="mb-5 inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1 text-xs text-muted">
            <GraduationCap className="size-3.5 text-accent" />Learn to Code. Think. Debug. Master.
          </p>
          <h1 className="text-4xl font-semibold leading-[1.1] tracking-tight md:text-[56px]">
            Don't Just Write Code.<br /><span className="text-accent">Learn to Think Like a Programmer.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-xl text-base leading-relaxed text-muted md:text-lg">
            Your personal AI programming mentor. Understand concepts, debug smarter, and build real problem-solving skills.
          </p>
          <div className="mt-9 flex flex-col justify-center gap-3 sm:flex-row">
            <Link to={start} className="inline-flex h-11 items-center justify-center gap-2 rounded-md bg-accent px-6 text-[15px] font-medium text-white hover:bg-accent-hover">
              Start Learning <ArrowRight className="size-4" />
            </Link>
            <a href="#features" className="inline-flex h-11 items-center justify-center rounded-md border border-line bg-surface px-6 text-[15px] font-medium hover:bg-surface-3">Explore Features</a>
          </div>
        </div>
        <div className="mx-auto mt-16 max-w-5xl"><WorkspacePreview /></div>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-line bg-surface/40 py-20">
        <div className="mx-auto max-w-6xl px-5">
          <div className="max-w-2xl">
            <p className="text-[13px] font-medium text-accent">Features</p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight">A mentor, not an answer machine</h2>
            <p className="mt-3 text-muted">Most AI assistants hand you code. CodeMentor helps you write it yourself.</p>
          </div>
          <div className="mt-12 grid gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, body }) => (
              <div key={title} className="bg-surface p-6">
                <Icon className="size-5 text-accent" />
                <h3 className="mt-4 font-semibold">{title}</h3>
                <p className="mt-2 text-[13px] leading-relaxed text-muted">{body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="how" className="py-20">
        <div className="mx-auto max-w-6xl px-5">
          <p className="text-[13px] font-medium text-accent">How it works</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight">Five steps, repeated, make a programmer</h2>
          <ol className="mt-12 grid gap-6 md:grid-cols-5">
            {STEPS.map((s, i) => (
              <li key={s.title} className="relative">
                <span className="flex size-8 items-center justify-center rounded-full border border-line-strong bg-surface font-mono text-xs text-accent">{i + 1}</span>
                <h3 className="mt-4 text-[15px] font-semibold">{s.title}</h3>
                <p className="mt-1.5 text-[13px] text-muted">{s.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* Why + languages */}
      <section id="about" className="border-t border-line bg-surface/40 py-20">
        <div className="mx-auto grid max-w-6xl gap-12 px-5 lg:grid-cols-2">
          <div>
            <p className="text-[13px] font-medium text-accent">Why CodeMentor AI?</p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight">Built to make you independent</h2>
            <p className="mt-4 leading-relaxed text-muted">
              Beginners copy code they don't understand, lean on generated answers, and never learn to read an error message.
              CodeMentor flips that: it holds the answer back, explains <em>why</em> errors happen, and tracks which concepts still trip you up.
            </p>
            <ul className="mt-6 space-y-3 text-[14px]">
              {[
                [Target, 'Hints that respect your effort. "Next Hint" never jumps straight to the answer.'],
                [ShieldCheck, 'Honest diagnostics. Errors come from real compilers in an isolated sandbox, and AI guesses are labeled.'],
                [GraduationCap, 'Explanations at your level, whether you are a beginner, intermediate or advanced.'],
              ].map(([Icon, t]) => <li key={t} className="flex gap-3"><Icon className="mt-0.5 size-4 shrink-0 text-accent" /><span className="text-muted">{t}</span></li>)}
            </ul>
          </div>
          <div className="space-y-6">
            <div className="rounded-lg border border-line bg-surface p-6">
              <h3 className="font-semibold">Supported languages</h3>
              <div className="mt-4 flex flex-wrap gap-2">
                {['Python', 'JavaScript', 'C', 'C++', 'Java'].map((l) => (
                  <span key={l} className="rounded-md border border-line bg-surface-2 px-3 py-1.5 font-mono text-[13px]">{l}</span>
                ))}
              </div>
            </div>
            <div className="rounded-lg border border-line bg-surface p-6">
              <h3 className="font-semibold">Benefits for students</h3>
              <ul className="mt-4 grid gap-2.5 text-[13px] text-muted sm:grid-cols-2">
                {['Understand concepts, not just syntax', 'Learn to read real error messages', 'Know exactly which topics to revise',
                  'Practice with instant, fair feedback', 'Build a daily coding habit', 'Gain confidence for exams & interviews'].map((b) => (
                  <li key={b} className="flex gap-2"><CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-success" />{b}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="py-20">
        <div className="mx-auto max-w-4xl px-5 text-center">
          <h2 className="text-3xl font-semibold tracking-tight">Start thinking like a programmer today</h2>
          <p className="mx-auto mt-3 max-w-lg text-muted">Create a free account and solve your first problem in under five minutes.</p>
          <Link to={start} className="mt-8 inline-flex h-11 items-center gap-2 rounded-md bg-accent px-6 text-[15px] font-medium text-white hover:bg-accent-hover">
            Get Started <ArrowRight className="size-4" />
          </Link>
        </div>
      </section>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-5 py-8 text-[13px] text-muted md:flex-row">
          <Logo />
          <p>© {new Date().getFullYear()} CodeMentor AI · Learn to Code. Think. Debug. Master.</p>
          <div className="flex gap-5"><a href="#features" className="hover:text-fg">Features</a><a href="#how" className="hover:text-fg">How it works</a><Link to="/login" className="hover:text-fg">Login</Link></div>
        </div>
      </footer>
    </div>
  )
}
