import { CheckCircle2, Circle, CircleDot, ListChecks, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Card, DifficultyBadge, EmptyState, ErrorState, PageHeader, PageLoader, Select } from '../components/ui'
import { problemsApi } from '../lib/api'
import { LANGUAGES } from '../lib/languages'
import { useApi } from '../lib/useApi'

const STATUS = {
  solved: { icon: CheckCircle2, cls: 'text-success', label: 'Solved' },
  attempted: { icon: CircleDot, cls: 'text-warning', label: 'Attempted' },
  unattempted: { icon: Circle, cls: 'text-subtle', label: 'Not started' },
}

export default function Problems() {
  const [filters, setFilters] = useState({ difficulty: '', topic: '', language: '', status: '' })
  const [search, setSearch] = useState('')
  const { data: all, error, loading, reload } = useApi(() => problemsApi.list())

  const topics = useMemo(() => {
    const m = new Map()
    ;(all || []).forEach((p) => m.set(p.topic, p.topic_name))
    return [...m.entries()]
  }, [all])

  const list = useMemo(() => (all || []).filter((p) =>
    (!filters.difficulty || p.difficulty === filters.difficulty)
    && (!filters.topic || p.topic === filters.topic)
    && (!filters.language || p.supported_languages.includes(filters.language))
    && (!filters.status || p.status === filters.status)
    && (!search || `${p.title} ${p.topic_name}`.toLowerCase().includes(search.toLowerCase()))), [all, filters, search])

  const set = (k) => (e) => setFilters({ ...filters, [k]: e.target.value })
  const solved = (all || []).filter((p) => p.status === 'solved').length

  return (
    <div>
      <PageHeader title="Practice Problems" description={all ? `${all.length} problems · ${solved} solved` : 'Sharpen your skills one problem at a time.'} />
      <Card className="mb-4 p-3">
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-[1fr_repeat(4,150px)]">
          <div className="flex h-9 items-center gap-2 rounded-md border border-line bg-surface-2 px-2.5 focus-within:border-accent">
            <Search className="size-4 text-subtle" />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search problems…" aria-label="Search problems" className="flex-1 bg-transparent text-sm focus:outline-none" />
          </div>
          <Select value={filters.difficulty} onChange={set('difficulty')} aria-label="Difficulty">
            <option value="">All difficulties</option><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option>
          </Select>
          <Select value={filters.topic} onChange={set('topic')} aria-label="Topic">
            <option value="">All topics</option>{topics.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </Select>
          <Select value={filters.language} onChange={set('language')} aria-label="Language">
            <option value="">All languages</option>{LANGUAGES.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </Select>
          <Select value={filters.status} onChange={set('status')} aria-label="Status">
            <option value="">Any status</option><option value="solved">Solved</option><option value="attempted">Attempted</option><option value="unattempted">Not started</option>
          </Select>
        </div>
      </Card>

      {loading ? <PageLoader /> : error ? <ErrorState error={error} onRetry={reload} /> : list.length === 0 ? (
        <Card><EmptyState icon={ListChecks} title="No problems match" description="Try clearing a filter or changing your search." /></Card>
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {list.map((p) => {
            const st = STATUS[p.status]
            return (
              <Link key={p.id} to={`/problems/${p.id}`} className="group rounded-lg border border-line bg-surface p-4 transition-colors hover:border-line-strong hover:bg-surface-2">
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-[14px] font-medium group-hover:text-accent">{p.title}</h3>
                  <st.icon className={`size-4 shrink-0 ${st.cls}`} aria-label={st.label} />
                </div>
                <div className="mt-3 flex items-center gap-2"><DifficultyBadge difficulty={p.difficulty} /><span className="text-xs text-muted">{p.topic_name}</span></div>
              </Link>
            )
          })}
        </div>
      )}
    </div>
  )
}
