import {
  Activity, ArrowRight, Bot, BookOpen, CheckCircle2, Clock, Code2, Flame, Gauge, ListChecks, Sparkles, Target, TrendingUp,
} from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { HBarChart, Legend, TimeBarChart } from '../components/charts'
import {
  Badge, Button, Card, CardHeader, DifficultyBadge, EmptyState, ErrorState, PageLoader, ProgressBar, StatusBadge,
} from '../components/ui'
import { dashboardApi } from '../lib/api'
import { timeAgo } from '../lib/format'
import { useApi } from '../lib/useApi'

function Stat({ icon: Icon, label, value, sub }) {
  return (
    <Card className="p-4">
      <div className="flex items-center gap-2 text-xs text-muted"><Icon className="size-3.5" />{label}</div>
      <p className="mt-2 text-2xl font-semibold tabular-nums tracking-tight">{value}</p>
      {sub && <p className="mt-0.5 text-xs text-subtle">{sub}</p>}
    </Card>
  )
}

function greeting() {
  const h = new Date().getHours()
  return h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening'
}

export default function Dashboard() {
  const navigate = useNavigate()
  const { data, error, loading, reload } = useApi(() => dashboardApi.get())
  if (loading) return <PageLoader />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const { stats, user } = data
  const firstName = user.full_name.split(' ')[0]
  const hasActivity = stats.total_submissions > 0
  const weekHasData = data.weekly_activity.some((d) => d.submissions || d.minutes)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">{greeting()}, {firstName}</h1>
          <p className="mt-1 text-[13px] text-muted">
            {hasActivity ? data.recommendations.message : "Let's solve your first problem — your progress will appear here as you go."}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="primary" icon={Code2} onClick={() => navigate('/editor')}>Start Coding</Button>
          <Button size="sm" icon={Bot} onClick={() => navigate('/mentor')}>Ask AI Mentor</Button>
          <Button size="sm" icon={ListChecks} onClick={() => navigate('/problems')}>Practice Problems</Button>
          <Button size="sm" icon={BookOpen} onClick={() => navigate('/learning-path')}>Continue Learning</Button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat icon={Target} label="Problems attempted" value={stats.problems_attempted} sub={`of ${stats.total_problems} available`} />
        <Stat icon={CheckCircle2} label="Problems solved" value={stats.problems_solved} sub={`${stats.total_submissions} submissions`} />
        <Stat icon={Flame} label="Current streak" value={`${stats.current_streak_days}d`} sub={stats.current_streak_days ? 'Keep it going!' : 'Code today to start one'} />
        <Stat icon={Clock} label="Coding time" value={stats.total_coding_minutes >= 60 ? `${(stats.total_coding_minutes / 60).toFixed(1)}h` : `${stats.total_coding_minutes}m`} sub="Active time in the editor" />
        <Stat icon={Gauge} label="Test success rate" value={stats.average_test_success_rate === null ? '—' : `${Math.round(stats.average_test_success_rate)}%`} sub="Across all submissions" />
        <Stat icon={TrendingUp} label="Overall progress" value={`${Math.round(stats.overall_progress)}%`} sub={`${stats.topics_completed}/${stats.topics_total} topics complete`} />
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Topic-wise performance" subtitle="Mastery combines problems solved and submission accuracy" icon={Activity}
            action={<Link to="/analytics" className="text-xs text-accent hover:underline">View analytics</Link>} />
          <div className="p-4">
            {data.topic_performance.length
              ? <HBarChart data={data.topic_performance} dataKey="mastery_score" />
              : <EmptyState title="No topic data yet" description="Submit a solution to any practice problem and your mastery per topic will show up here."
                  action={<Button size="sm" variant="primary" onClick={() => navigate('/problems')}>Browse problems</Button>} />}
          </div>
        </Card>

        <Card>
          <CardHeader title="Recommended next steps" subtitle="Based on your stored results" icon={Sparkles} />
          <div className="divide-y divide-line">
            {data.recommendations.items.map((r) => (
              <button key={r.topic} onClick={() => navigate(r.problem_id ? `/mentor?problem=${r.problem_id}` : '/learning-path')}
                className="group flex w-full items-start gap-3 px-5 py-3.5 text-left hover:bg-surface-2 cursor-pointer">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <p className="text-[13px] font-medium">{r.title}</p>
                    {r.type === 'strengthen' && <Badge tone="warning">Needs work</Badge>}
                  </div>
                  <p className="mt-0.5 text-xs text-muted">{r.reason}</p>
                  {r.problem_title && <p className="mt-1.5 flex items-center gap-2 text-xs text-subtle">Try: <span className="text-fg">{r.problem_title}</span><DifficultyBadge difficulty={r.difficulty} /></p>}
                </div>
                <ArrowRight className="mt-1 size-4 text-subtle group-hover:text-accent" />
              </button>
            ))}
          </div>
        </Card>
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Weekly activity" subtitle="Last 7 days" icon={Activity}
            action={<Legend items={['Submissions', 'Accepted']} />} />
          <div className="p-4">
            {weekHasData
              ? <TimeBarChart data={data.weekly_activity} series={[{ key: 'submissions', name: 'Submissions' }, { key: 'accepted', name: 'Accepted' }]} />
              : <EmptyState title="No activity this week" description="Run or submit code and your daily activity will be charted here." />}
          </div>
        </Card>

        <Card>
          <CardHeader title="Skills" icon={CheckCircle2} />
          <div className="space-y-4 p-5">
            <div>
              <p className="text-xs font-medium text-muted">Mastered</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {data.skills_mastered.length ? data.skills_mastered.map((s) => <Badge key={s} tone="success">{s}</Badge>)
                  : <p className="text-xs text-subtle">Complete a topic to master it.</p>}
              </div>
            </div>
            <div>
              <p className="text-xs font-medium text-muted">Needs improvement</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {data.needs_improvement.length ? data.needs_improvement.map((s) => <Badge key={s} tone="warning">{s}</Badge>)
                  : <p className="text-xs text-subtle">No weak topics detected yet.</p>}
              </div>
            </div>
            <div>
              <div className="mb-1.5 flex justify-between text-xs"><span className="text-muted">Learning path</span><span className="tabular-nums">{Math.round(stats.overall_progress)}%</span></div>
              <ProgressBar value={stats.overall_progress} />
            </div>
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader title="Recent activity" icon={Clock} action={<Link to="/submissions" className="text-xs text-accent hover:underline">All submissions</Link>} />
        {data.recent_activity.length === 0
          ? <EmptyState title="Nothing here yet" description="Your submissions and mentor sessions will appear here." />
          : (
            <ul className="divide-y divide-line">
              {data.recent_activity.map((a) => (
                <li key={`${a.type}-${a.id}`}>
                  <Link to={a.type === 'submission' ? `/submissions/${a.id}` : `/mentor?session=${a.id}${a.problem_id ? `&problem=${a.problem_id}` : ''}`}
                    className="flex items-center gap-3 px-5 py-3 hover:bg-surface-2">
                    <span className="rounded-md bg-surface-3 p-1.5">{a.type === 'submission' ? <Code2 className="size-3.5 text-muted" /> : <Bot className="size-3.5 text-muted" />}</span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[13px] font-medium">{a.title}</p>
                      <p className="text-xs text-muted">{a.detail}</p>
                    </div>
                    {a.status && <StatusBadge status={a.status} />}
                    <span className="w-16 text-right text-xs text-subtle">{timeAgo(a.at)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
      </Card>
    </div>
  )
}
