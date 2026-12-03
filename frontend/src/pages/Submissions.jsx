import { ChevronLeft, ChevronRight, FileClock } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button, Card, EmptyState, ErrorState, PageHeader, PageLoader, StatusBadge } from '../components/ui'
import { submissionsApi } from '../lib/api'
import { formatDateTime } from '../lib/format'
import { languageLabel } from '../lib/languages'
import { useApi } from '../lib/useApi'

const PAGE = 20

export default function Submissions() {
  const navigate = useNavigate()
  const [page, setPage] = useState(0)
  const { data, error, loading, reload } = useApi(() => submissionsApi.list({ limit: PAGE, offset: page * PAGE }), [page])
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE)) : 1

  return (
    <div>
      <PageHeader title="My Submissions" description={data ? `${data.total} submissions` : ' '} />
      <Card>
        {loading ? <PageLoader /> : error ? <ErrorState error={error} onRetry={reload} /> : data.items.length === 0 ? (
          <EmptyState icon={FileClock} title="No submissions yet" description="Submit a solution to a practice problem and it will be listed here."
            action={<Button size="sm" variant="primary" onClick={() => navigate('/problems')}>Browse problems</Button>} />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-[13px]">
                <thead className="border-b border-line text-xs text-muted">
                  <tr>{['Problem', 'Language', 'Submitted', 'Result', 'Tests passed', 'Execution'].map((h) => <th key={h} className="px-5 py-3 font-medium">{h}</th>)}</tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.items.map((s) => (
                    <tr key={s.id} onClick={() => navigate(`/submissions/${s.id}`)} className="cursor-pointer hover:bg-surface-2">
                      <td className="px-5 py-3"><Link to={`/submissions/${s.id}`} className="font-medium hover:text-accent" onClick={(e) => e.stopPropagation()}>{s.problem_title}</Link>
                        <p className="text-xs text-subtle">{s.topic_name}</p></td>
                      <td className="px-5 py-3 text-muted">{languageLabel(s.language)}</td>
                      <td className="px-5 py-3 text-muted">{formatDateTime(s.created_at)}</td>
                      <td className="px-5 py-3"><StatusBadge status={s.execution_status} /></td>
                      <td className="px-5 py-3 tabular-nums">{s.tests_passed}/{s.tests_total}</td>
                      <td className="px-5 py-3 text-xs text-muted">{s.execution_status === 'unavailable' ? 'Not executed (sandbox offline)' : 'Executed in sandbox'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {pages > 1 && (
              <div className="flex items-center justify-between border-t border-line px-5 py-3 text-xs text-muted">
                <span>Page {page + 1} of {pages}</span>
                <div className="flex gap-1.5">
                  <Button size="xs" icon={ChevronLeft} disabled={page === 0} onClick={() => setPage(page - 1)}>Prev</Button>
                  <Button size="xs" disabled={page + 1 >= pages} onClick={() => setPage(page + 1)}>Next<ChevronRight className="size-3.5" /></Button>
                </div>
              </div>
            )}
          </>
        )}
      </Card>
    </div>
  )
}
