import { ArrowLeft, Bot, Code2 } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import Markdown from '../components/Markdown'
import { Badge, Button, Card, CardHeader, DifficultyBadge, ErrorState, PageLoader, StatusBadge } from '../components/ui'
import { problemsApi, submissionsApi } from '../lib/api'
import { timeAgo } from '../lib/format'
import { languageLabel } from '../lib/languages'
import { useApi } from '../lib/useApi'

export default function ProblemDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { data: p, error, loading, reload } = useApi(() => problemsApi.get(id), [id])
  const subs = useApi(() => submissionsApi.list({ problem_id: id, limit: 10 }), [id])
  if (loading) return <PageLoader />
  if (error) return <ErrorState error={error} onRetry={reload} />

  const Section = ({ title, children }) => <div><h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-subtle">{title}</h3>{children}</div>
  return (
    <div className="space-y-5">
      <Link to="/problems" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-fg"><ArrowLeft className="size-4" />All problems</Link>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">{p.title}</h1>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <DifficultyBadge difficulty={p.difficulty} /><Badge>{p.topic_name}</Badge>
            {p.status === 'solved' && <Badge tone="success">Solved</Badge>}{p.status === 'attempted' && <Badge tone="warning">Attempted</Badge>}
            <span className="text-xs text-muted">{p.supported_languages.map(languageLabel).join(' · ')}</span>
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="primary" icon={Code2} onClick={() => navigate(`/mentor?problem=${p.id}`)}>Start solving</Button>
          <Button icon={Bot} onClick={() => navigate(`/mentor?problem=${p.id}`)}>Solve with mentor</Button>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="space-y-5 p-5 lg:col-span-2">
          <Markdown>{p.description}</Markdown>
          <div className="grid gap-5 md:grid-cols-2">
            <Section title="Input"><Markdown>{p.input_format}</Markdown></Section>
            <Section title="Output"><Markdown>{p.output_format}</Markdown></Section>
          </div>
          <Section title="Constraints"><p className="font-mono text-xs text-muted">{p.constraints}</p></Section>
          <Section title={`Examples (${p.sample_tests.length} shown · ${p.hidden_test_count} hidden tests)`}>
            <div className="space-y-3">
              {p.sample_tests.map((t, i) => (
                <div key={t.id} className="grid gap-2 md:grid-cols-2">
                  <div><p className="mb-1 text-xs text-muted">Input {i + 1}</p><pre className="rounded-md border border-line bg-bg p-2.5 font-mono text-xs whitespace-pre-wrap">{t.input}</pre></div>
                  <div><p className="mb-1 text-xs text-muted">Output {i + 1}</p><pre className="rounded-md border border-line bg-bg p-2.5 font-mono text-xs whitespace-pre-wrap">{t.expected_output}</pre></div>
                </div>
              ))}
            </div>
          </Section>
        </Card>
        <Card className="self-start">
          <CardHeader title="Your submissions" />
          {subs.loading ? <PageLoader /> : !subs.data?.items.length ? <p className="px-5 py-6 text-center text-xs text-muted">No submissions yet.</p> : (
            <ul className="divide-y divide-line">
              {subs.data.items.map((s) => (
                <li key={s.id}><Link to={`/submissions/${s.id}`} className="flex items-center justify-between px-5 py-2.5 text-xs hover:bg-surface-2">
                  <span className="text-muted">{languageLabel(s.language)} · {s.tests_passed}/{s.tests_total} · {timeAgo(s.created_at)}</span><StatusBadge status={s.execution_status} />
                </Link></li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  )
}
