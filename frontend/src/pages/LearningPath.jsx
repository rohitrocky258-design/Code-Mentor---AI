import { CheckCircle2, ChevronDown, Circle, CircleDot, Info, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge, Card, DifficultyBadge, ErrorState, PageHeader, PageLoader, ProgressBar, cx } from '../components/ui'
import { learningApi } from '../lib/api'
import { useApi } from '../lib/useApi'

const TOPIC_STATUS = {
  completed: { icon: CheckCircle2, cls: 'text-success', label: 'Completed' },
  in_progress: { icon: CircleDot, cls: 'text-warning', label: 'In progress' },
  not_started: { icon: Circle, cls: 'text-subtle', label: 'Not started' },
}

function Topic({ t, recommended }) {
  const [open, setOpen] = useState(recommended)
  const st = TOPIC_STATUS[t.status]
  return (
    <div className={cx('rounded-md border', recommended ? 'border-accent/50 bg-accent-soft' : 'border-line bg-surface-2')}>
      <button onClick={() => setOpen((o) => !o)} className="flex w-full items-center gap-3 px-3.5 py-3 text-left cursor-pointer" aria-expanded={open}>
        <st.icon className={cx('size-4 shrink-0', st.cls)} aria-label={st.label} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[13px] font-medium">{t.name}</span>
            {recommended && <Badge tone="accent"><Sparkles className="size-3" />Recommended next</Badge>}
          </div>
          <p className="mt-0.5 text-xs text-muted">
            {t.problems_solved}/{t.problems_total} solved · needs {t.required_to_complete} · mastery {Math.round(t.mastery_score)}%
            {t.accuracy !== null && ` · ${Math.round(t.accuracy)}% accepted`}
          </p>
        </div>
        <div className="hidden w-28 sm:block"><ProgressBar value={t.mastery_score} tone={t.status === 'completed' ? 'success' : 'accent'} /></div>
        <ChevronDown className={cx('size-4 text-subtle transition-transform', open && 'rotate-180')} />
      </button>
      {open && (
        <ul className="border-t border-line px-3.5 py-2">
          {t.problems.length === 0 && <li className="py-1 text-xs text-muted">No practice problems for this topic yet.</li>}
          {t.problems.map((p) => (
            <li key={p.id}>
              <Link to={`/mentor?problem=${p.id}`} className="flex items-center gap-2 rounded px-1 py-1.5 text-xs hover:bg-surface-3">
                {p.solved ? <CheckCircle2 className="size-3.5 text-success" /> : <Circle className="size-3.5 text-subtle" />}
                <span className="flex-1">{p.title}</span><DifficultyBadge difficulty={p.difficulty} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function LearningPath() {
  const { data, error, loading, reload } = useApi(() => learningApi.path())
  if (loading) return <PageLoader />
  if (error) return <ErrorState error={error} onRetry={reload} />
  return (
    <div>
      <PageHeader title="Learning Path" description={`${data.completed_topics} of ${data.total_topics} topics complete`} />
      <Card className="mb-6 p-5">
        <div className="flex items-center justify-between text-[13px]"><span className="font-medium">Overall progress</span><span className="tabular-nums text-muted">{Math.round(data.overall_progress)}%</span></div>
        <ProgressBar className="mt-2" value={data.overall_progress} />
        <p className="mt-3 flex items-start gap-2 text-xs text-muted"><Info className="mt-0.5 size-3.5 shrink-0" />{data.completion_rule}</p>
      </Card>
      <ol className="space-y-6">
        {data.levels.map((lvl) => (
          <li key={lvl.level}>
            <Card className="p-5">
              <div className="mb-4 flex flex-wrap items-center gap-3">
                <span className="flex size-8 items-center justify-center rounded-full border border-line-strong font-mono text-xs text-accent">{lvl.level}</span>
                <div className="min-w-0 flex-1">
                  <h2 className="text-[15px] font-semibold">Level {lvl.level} — {lvl.title}</h2>
                  <p className="text-xs text-muted">{lvl.completed_topics}/{lvl.total_topics} topics complete · {lvl.difficulty}</p>
                </div>
                <div className="w-40"><ProgressBar value={lvl.progress} tone={lvl.progress === 100 ? 'success' : 'accent'} /></div>
              </div>
              <div className="grid gap-2 md:grid-cols-2">
                {lvl.topics.map((t) => <Topic key={t.topic} t={t} recommended={t.topic === data.recommended_topic} />)}
              </div>
            </Card>
          </li>
        ))}
      </ol>
    </div>
  )
}
