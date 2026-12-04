import { ChartLine } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { HBarChart, Legend, TimeBarChart, TimeLineChart } from '../components/charts'
import { Button, Card, CardHeader, EmptyState, ErrorState, PageHeader, PageLoader, ProgressBar, Tabs } from '../components/ui'
import { dashboardApi } from '../lib/api'
import { languageLabel } from '../lib/languages'
import { statusMeta } from '../lib/format'
import { useApi } from '../lib/useApi'

function TopicList({ title, items, empty }) {
  return (
    <Card>
      <CardHeader title={title} />
      <div className="space-y-3 p-5">
        {items.length === 0 ? <p className="text-xs text-muted">{empty}</p> : items.map((t) => (
          <div key={t.topic}>
            <div className="mb-1 flex justify-between text-[13px]"><span>{t.name}</span><span className="tabular-nums text-muted">{Math.round(t.mastery_score)}%</span></div>
            <ProgressBar value={t.mastery_score} />
          </div>
        ))}
      </div>
    </Card>
  )
}

export default function Analytics() {
  const navigate = useNavigate()
  const [days, setDays] = useState('30')
  const { data, error, loading, reload } = useApi(() => dashboardApi.analytics(Number(days)), [days])

  const header = (
    <PageHeader title="Analytics" description="Every number here is computed from your stored submissions and activity."
      actions={<Tabs value={days} onChange={setDays} tabs={[{ id: '7', label: '7 days' }, { id: '30', label: '30 days' }, { id: '90', label: '90 days' }]} />} />
  )
  if (loading) return <>{header}<PageLoader /></>
  if (error) return <>{header}<ErrorState error={error} onRetry={reload} /></>
  if (!data.has_data) {
    return <>{header}<Card><EmptyState icon={ChartLine} title="No analytics yet" description="Analytics appear after your first executed submission."
      action={<Button size="sm" variant="primary" onClick={() => navigate('/problems')}>Solve a problem</Button>} /></Card></>
  }
  const p = data.learning_progress
  const tiles = [
    ['Problems solved', p.problems_solved], ['Submissions', p.total_submissions],
    ['Test success rate', data.test_success_rate === null ? '—' : `${Math.round(data.test_success_rate)}%`], ['Learning progress', `${Math.round(p.overall_progress)}%`],
    ['Hints used', data.hints_used_total ?? 0], ['Errors made', data.errors_total ?? 0],
  ]
  return (
    <div className="space-y-6">
      {header}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
        {tiles.map(([l, v]) => <Card key={l} className="p-4"><p className="text-xs text-muted">{l}</p><p className="mt-1.5 text-2xl font-semibold tabular-nums">{v}</p></Card>)}
      </div>
      <div className="grid gap-6 xl:grid-cols-2">
        <Card><CardHeader title="Problems solved over time" subtitle="Cumulative distinct problems accepted" />
          <div className="p-4"><TimeLineChart data={data.solved_over_time} dataKey="solved" name="Solved" /></div></Card>
        <Card><CardHeader title="Coding activity" subtitle="Submissions and accepted submissions per day" action={<Legend items={['Submissions', 'Accepted']} />} />
          <div className="p-4"><TimeBarChart data={data.daily_activity.map((d) => ({ ...d, label: d.date.slice(5) }))} series={[{ key: 'submissions', name: 'Submissions' }, { key: 'accepted', name: 'Accepted' }]} /></div></Card>
      </div>
      <Card>
        <CardHeader title="Topic-wise accuracy" subtitle="Share of submissions accepted, per topic" />
        <div className="grid gap-4 p-4 lg:grid-cols-[1fr_320px]">
          <HBarChart data={data.topic_accuracy} dataKey="accuracy" />
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-muted"><tr><th className="py-1.5 font-medium">Topic</th><th className="font-medium">Subs</th><th className="font-medium">Accepted</th><th className="font-medium">Test pass</th></tr></thead>
              <tbody className="divide-y divide-line">
                {data.topic_accuracy.map((t) => <tr key={t.topic}><td className="py-1.5">{t.name}</td><td className="tabular-nums">{t.submissions}</td><td className="tabular-nums">{t.accepted}</td><td className="tabular-nums">{Math.round(t.test_pass_rate)}%</td></tr>)}
              </tbody>
            </table>
          </div>
        </div>
      </Card>
      <Card>
        <CardHeader title="Hints & errors by topic" subtitle="How often you asked for hints and hit errors, per topic" />
        <div className="overflow-x-auto p-4">
          {data.topic_hints?.length ? (
            <table className="w-full text-left text-xs">
              <thead className="text-muted"><tr><th className="py-1.5 font-medium">Topic</th><th className="font-medium">Hints</th><th className="font-medium">Errors</th><th className="font-medium">Attempts</th></tr></thead>
              <tbody className="divide-y divide-line">
                {data.topic_hints.map((t) => <tr key={t.topic}><td className="py-1.5">{t.name}</td><td className="tabular-nums">{t.hints_used}</td><td className="tabular-nums">{t.errors}</td><td className="tabular-nums">{t.attempts}</td></tr>)}
              </tbody>
            </table>
          ) : <p className="text-xs text-muted">No hints or errors logged yet.</p>}
        </div>
      </Card>
      <div className="grid gap-6 lg:grid-cols-3">
        <TopicList title="Strongest topics" items={data.strongest_topics} empty="Solve more problems to find your strengths." />
        <TopicList title="Weakest topics" items={data.weakest_topics} empty="No weak topics yet." />
        <Card>
          <CardHeader title="Breakdown" />
          <div className="space-y-4 p-5 text-[13px]">
            <div><p className="mb-1.5 text-xs text-muted">Languages</p>{data.languages.map((l) => <div key={l.language} className="flex justify-between py-0.5"><span>{languageLabel(l.language)}</span><span className="tabular-nums text-muted">{l.submissions}</span></div>)}</div>
            <div><p className="mb-1.5 text-xs text-muted">Results</p>{data.status_breakdown.map((s) => <div key={s.status} className="flex justify-between py-0.5"><span>{statusMeta(s.status).label}</span><span className="tabular-nums text-muted">{s.count}</span></div>)}</div>
          </div>
        </Card>
      </div>
    </div>
  )
}
