import { CheckCircle2, Circle, CircleDot, FileCode2, History, ListTree, Save, Search, Trash2, X } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { languageLabel } from '../../lib/languages'
import { timeAgo } from '../../lib/format'
import Markdown from '../Markdown'
import { Button, DifficultyBadge, EmptyState, StatusBadge, Tabs, cx } from '../ui'

const STATUS_ICON = {
  solved: <CheckCircle2 className="size-3.5 shrink-0 text-success" />,
  attempted: <CircleDot className="size-3.5 shrink-0 text-warning" />,
  unattempted: <Circle className="size-3.5 shrink-0 text-subtle" />,
}

function ProblemView({ problem, onBrowse }) {
  if (!problem) {
    return <EmptyState icon={ListTree} title="Free coding mode" description="You're coding without a problem. Pick one to get tests, hints and progress tracking."
      action={<Button size="sm" variant="primary" onClick={onBrowse}>Browse problems</Button>} />
  }
  const Block = ({ title, children }) => children ? <div><p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-subtle">{title}</p>{children}</div> : null
  return (
    <div className="space-y-4 p-4">
      <div>
        <h2 className="text-[15px] font-semibold">{problem.title}</h2>
        <div className="mt-1.5 flex flex-wrap items-center gap-1.5"><DifficultyBadge difficulty={problem.difficulty} /><span className="text-xs text-muted">{problem.topic_name}</span>
          {problem.status === 'solved' && <span className="flex items-center gap-1 text-xs text-success"><CheckCircle2 className="size-3" />Solved</span>}</div>
      </div>
      <Markdown>{problem.description}</Markdown>
      <Block title="Input"><Markdown>{problem.input_format}</Markdown></Block>
      <Block title="Output"><Markdown>{problem.output_format}</Markdown></Block>
      <Block title="Example">
        <div className="grid gap-2">
          <pre className="rounded-md border border-line bg-bg p-2 font-mono text-xs">{problem.sample_input}</pre>
          <pre className="rounded-md border border-line bg-bg p-2 font-mono text-xs">{problem.sample_output}</pre>
        </div>
      </Block>
      <Block title="Constraints"><p className="font-mono text-xs text-muted">{problem.constraints}</p></Block>
    </div>
  )
}

function Browse({ problems, currentId, onPick }) {
  const [q, setQ] = useState('')
  const groups = useMemo(() => {
    const g = new Map()
    ;(problems || []).filter((p) => !q || p.title.toLowerCase().includes(q.toLowerCase()) || p.topic_name.toLowerCase().includes(q.toLowerCase()))
      .forEach((p) => { if (!g.has(p.topic_name)) g.set(p.topic_name, []); g.get(p.topic_name).push(p) })
    return [...g.entries()]
  }, [problems, q])
  return (
    <div>
      <div className="sticky top-0 z-10 border-b border-line bg-surface p-2">
        <div className="flex items-center gap-2 rounded-md border border-line bg-surface-2 px-2">
          <Search className="size-3.5 text-subtle" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search problems or topics" className="h-8 flex-1 bg-transparent text-xs focus:outline-none" />
        </div>
      </div>
      {!problems ? <p className="p-4 text-xs text-muted">Loading…</p> : groups.map(([topic, list]) => (
        <div key={topic} className="py-1">
          <p className="px-3 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wider text-subtle">{topic}</p>
          {list.map((p) => (
            <button key={p.id} onClick={() => onPick(p.id)}
              className={cx('flex w-full items-center gap-2 px-3 py-1.5 text-left text-xs hover:bg-surface-2 cursor-pointer', p.id === currentId && 'bg-accent-soft text-accent')}>
              {STATUS_ICON[p.status]}<span className="flex-1 truncate">{p.title}</span><DifficultyBadge difficulty={p.difficulty} />
            </button>
          ))}
        </div>
      ))}
    </div>
  )
}

function Saved({ snippets, onLoad, onDelete, onSave }) {
  return (
    <div className="p-2">
      <Button size="xs" icon={Save} className="mb-2 w-full" onClick={onSave}>Save current code</Button>
      {!snippets?.length ? <EmptyState icon={FileCode2} title="No saved snippets" description="Save code you want to keep or reuse." /> : snippets.map((s) => (
        <div key={s.id} className="group flex items-center gap-2 rounded-md px-2 py-1.5 hover:bg-surface-2">
          <button onClick={() => onLoad(s)} className="min-w-0 flex-1 text-left cursor-pointer">
            <p className="truncate text-xs font-medium">{s.title}</p>
            <p className="text-[11px] text-subtle">{languageLabel(s.language)} · {timeAgo(s.updated_at)}</p>
          </button>
          <button onClick={() => onDelete(s)} className="rounded p-1 text-subtle opacity-0 hover:text-danger group-hover:opacity-100 cursor-pointer" aria-label="Delete snippet"><Trash2 className="size-3.5" /></button>
        </div>
      ))}
    </div>
  )
}

function HistoryView({ sessions, submissions, onOpenSession, currentSessionId, problem }) {
  return (
    <div className="space-y-4 p-2">
      <div>
        <p className="px-1 pb-1 text-[11px] font-semibold uppercase tracking-wider text-subtle">Recent mentor sessions</p>
        {!sessions?.length ? <p className="px-1 text-xs text-muted">None yet.</p> : sessions.slice(0, 10).map((s) => (
          <button key={s.id} onClick={() => onOpenSession(s)}
            className={cx('block w-full rounded-md px-2 py-1.5 text-left hover:bg-surface-2 cursor-pointer', s.id === currentSessionId && 'bg-accent-soft')}>
            <p className="truncate text-xs font-medium">{s.title}</p>
            <p className="text-[11px] text-subtle">{languageLabel(s.language)} · {timeAgo(s.updated_at)}</p>
          </button>
        ))}
      </div>
      <div>
        <p className="px-1 pb-1 text-[11px] font-semibold uppercase tracking-wider text-subtle">{problem ? 'Submissions for this problem' : 'Previous submissions'}</p>
        {!submissions?.length ? <p className="px-1 text-xs text-muted">None yet.</p> : submissions.map((s) => (
          <Link key={s.id} to={`/submissions/${s.id}`} className="flex items-center gap-2 rounded-md px-2 py-1.5 hover:bg-surface-2">
            <div className="min-w-0 flex-1"><p className="truncate text-xs">{s.problem_title}</p><p className="text-[11px] text-subtle">{s.tests_passed}/{s.tests_total} · {timeAgo(s.created_at)}</p></div>
            <StatusBadge status={s.execution_status} />
          </Link>
        ))}
      </div>
    </div>
  )
}

export default function LeftPanel({ tab, setTab, problem, problems, onPick, snippets, onLoadSnippet, onDeleteSnippet, onSaveSnippet,
  sessions, submissions, onOpenSession, currentSessionId, onClose }) {
  return (
    <div className="flex h-full min-h-0 flex-col bg-surface">
      <div className="flex shrink-0 items-center justify-between border-b border-line pr-1">
        <Tabs size="sm" value={tab} onChange={setTab} className="px-1" tabs={[
          { id: 'problem', label: 'Problem' }, { id: 'browse', label: 'Topics' }, { id: 'saved', label: 'Saved' }, { id: 'history', label: 'History', icon: History },
        ]} />
        {onClose && <button onClick={onClose} className="rounded p-1 text-muted hover:bg-surface-3 cursor-pointer" aria-label="Hide panel"><X className="size-3.5" /></button>}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto">
        {tab === 'problem' && <ProblemView problem={problem} onBrowse={() => setTab('browse')} />}
        {tab === 'browse' && <Browse problems={problems} currentId={problem?.id} onPick={onPick} />}
        {tab === 'saved' && <Saved snippets={snippets} onLoad={onLoadSnippet} onDelete={onDeleteSnippet} onSave={onSaveSnippet} />}
        {tab === 'history' && <HistoryView sessions={sessions} submissions={submissions} onOpenSession={onOpenSession} currentSessionId={currentSessionId} problem={problem} />}
      </div>
    </div>
  )
}
