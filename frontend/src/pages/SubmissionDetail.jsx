import Editor from '@monaco-editor/react'
import { ArrowLeft, Bot, CheckCircle2, XCircle } from 'lucide-react'
import { Suspense } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Badge, Button, Card, CardHeader, ErrorState, Notice, PageLoader, StatusBadge } from '../components/ui'
import { submissionsApi } from '../lib/api'
import { formatDateTime } from '../lib/format'
import { LANGUAGES, languageLabel } from '../lib/languages'
import '../lib/monaco'
import { currentTheme } from '../lib/theme'
import { useApi } from '../lib/useApi'

export default function SubmissionDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { data: s, error, loading, reload } = useApi(() => submissionsApi.get(id), [id])
  if (loading) return <PageLoader />
  if (error) return <ErrorState error={error} onRetry={reload} />
  const r = s.results || {}

  return (
    <div className="space-y-5">
      <Link to="/submissions" className="inline-flex items-center gap-1.5 text-[13px] text-muted hover:text-fg"><ArrowLeft className="size-4" />All submissions</Link>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">{s.problem_title}</h1>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted">
            <StatusBadge status={s.execution_status} /><Badge>{languageLabel(s.language)}</Badge>
            <span>{s.tests_passed}/{s.tests_total} tests</span><span>· {formatDateTime(s.created_at)}</span>
          </div>
        </div>
        <Button icon={Bot} onClick={() => navigate(`/mentor?problem=${s.problem_id}`)}>Open in workspace</Button>
      </div>
      {s.execution_status === 'unavailable' && <Notice title="This submission was not executed">{r.message}</Notice>}
      <div className="grid gap-5 xl:grid-cols-2">
        <Card className="overflow-hidden">
          <CardHeader title="Source code" />
          <div className="h-[460px]">
            <Suspense fallback={<PageLoader />}>
              <Editor height="100%" value={s.source_code} language={LANGUAGES.find((l) => l.id === s.language)?.monaco}
                theme={currentTheme() === 'light' ? 'vs' : 'codementor-dark'}
                options={{ readOnly: true, minimap: { enabled: false }, fontSize: 13, scrollBeyondLastLine: false, fontFamily: 'JetBrains Mono, monospace' }} />
            </Suspense>
          </div>
        </Card>
        <Card>
          <CardHeader title="Results" subtitle={r.executed ? 'Executed in the Docker sandbox' : 'Not executed'} />
          <div className="space-y-2 p-4">
            {r.compile_output && s.execution_status === 'compile_error' && (
              <pre className="whitespace-pre-wrap rounded-md border border-line bg-bg p-3 font-mono text-xs text-danger">{r.compile_output}</pre>
            )}
            {(r.results || []).map((t, i) => (
              <div key={t.test_id} className="rounded-md border border-line p-3 text-xs">
                <div className="flex items-center gap-2">
                  {t.passed ? <CheckCircle2 className="size-4 text-success" /> : <XCircle className="size-4 text-danger" />}
                  <span className="font-medium">Test {i + 1}</span>{t.hidden && <Badge>Hidden</Badge>}
                  <span className="ml-auto text-subtle">{t.status.replace('_', ' ')} · {t.execution_time_ms} ms</span>
                </div>
                {!t.hidden && !t.passed && (
                  <div className="mt-2 grid gap-2 md:grid-cols-3">
                    {[['Input', t.input], ['Expected', t.expected_output], ['Got', `${t.actual_output || ''}${t.stderr ? `\n${t.stderr}` : ''}`]].map(([l, v]) => (
                      <div key={l}><p className="mb-1 text-muted">{l}</p><pre className="whitespace-pre-wrap rounded border border-line bg-bg p-2 font-mono">{v}</pre></div>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {!r.results?.length && s.execution_status !== 'compile_error' && <p className="text-xs text-muted">No test results stored.</p>}
          </div>
        </Card>
      </div>
    </div>
  )
}
