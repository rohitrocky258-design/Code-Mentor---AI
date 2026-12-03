import {
  CheckCircle2, ChevronDown, ChevronUp, CircleAlert, FlaskConical, Play, ScanSearch, SquareTerminal, TerminalSquare, XCircle,
} from 'lucide-react'
import { Badge, Button, EmptyState, Notice, StatusBadge, Tabs, cx } from '../ui'

const SOURCE_LABEL = {
  compiler: 'Compiler', runtime: 'Runtime', syntax: 'Syntax check', pylint: 'Pylint', flake8: 'Flake8', eslint: 'ESLint',
}

function Pre({ children, tone }) {
  return (
    <pre className={cx('max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-md border border-line bg-bg p-2.5 font-mono text-[12px] leading-5',
      tone === 'danger' ? 'text-danger' : 'text-fg')}>{children || <span className="text-subtle">(empty)</span>}</pre>
  )
}

function UnavailableNotice({ message }) {
  return (
    <Notice title="Code was not executed">
      {message}
      <span className="mt-1 block">Nothing was run on the server host — CodeMentor never falls back to unsafe execution.</span>
    </Notice>
  )
}

function OutputTab({ run }) {
  if (!run) return <EmptyState icon={Play} title="No output yet" description="Press Run to execute your code in the secure sandbox." />
  if (run.status === 'unavailable') return <UnavailableNotice message={run.message} />
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
        <StatusBadge status={run.status} />
        {run.exit_code !== null && run.exit_code !== undefined && <span>exit code {run.exit_code}</span>}
        <span>· {run.execution_time_ms} ms (incl. sandbox start-up)</span>
        {run.output_truncated && <Badge tone="warning">Output truncated</Badge>}
      </div>
      {run.message && run.status !== 'success' && <p className="text-[13px] text-warning">{run.message}</p>}
      {run.compile_output && <div><p className="mb-1 text-xs font-medium text-muted">Compiler</p><Pre tone={run.status === 'compile_error' ? 'danger' : undefined}>{run.compile_output}</Pre></div>}
      {run.status !== 'compile_error' && <div><p className="mb-1 text-xs font-medium text-muted">Standard output</p><Pre>{run.stdout}</Pre></div>}
      {run.stderr && run.status !== 'compile_error' && <div><p className="mb-1 text-xs font-medium text-muted">Standard error</p><Pre tone="danger">{run.stderr}</Pre></div>}
    </div>
  )
}

function ProblemsTab({ diagnostics, onJump }) {
  if (!diagnostics.length) return <EmptyState icon={CheckCircle2} title="No problems detected" description="Run, test or analyze your code to collect real diagnostics." />
  return (
    <ul className="divide-y divide-line rounded-md border border-line">
      {diagnostics.map((d, i) => (
        <li key={i}>
          <button onClick={() => d.line && onJump(d.line, d.column)} className="flex w-full items-start gap-2.5 px-3 py-2 text-left hover:bg-surface-2 cursor-pointer">
            {d.severity === 'error' ? <XCircle className="mt-0.5 size-3.5 shrink-0 text-danger" /> : <CircleAlert className={cx('mt-0.5 size-3.5 shrink-0', d.severity === 'warning' ? 'text-warning' : 'text-muted')} />}
            <span className="min-w-0 flex-1 font-mono text-[12px]">{d.message}</span>
            <Badge tone="success" className="shrink-0">Actual · {SOURCE_LABEL[d.source] || d.source}</Badge>
            <span className="w-14 shrink-0 text-right text-xs text-subtle">{d.line ? `Ln ${d.line}` : ''}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}

function TestsTab({ problem, tests }) {
  if (!problem) return <EmptyState icon={FlaskConical} title="No problem selected" description="Choose a practice problem to run its test cases." />
  if (tests?.status === 'unavailable') return <UnavailableNotice message={tests.message} />
  if (!tests) {
    return (
      <div className="space-y-3">
        <p className="text-xs text-muted">{problem.sample_tests.length} sample test(s) shown · {problem.hidden_test_count} hidden test(s) run on Run Tests / Submit</p>
        {problem.sample_tests.map((t, i) => (
          <div key={t.id} className="grid gap-2 md:grid-cols-2">
            <div><p className="mb-1 text-xs font-medium text-muted">Sample {i + 1} · input</p><Pre>{t.input}</Pre></div>
            <div><p className="mb-1 text-xs font-medium text-muted">Expected output</p><Pre>{t.expected_output}</Pre></div>
          </div>
        ))}
      </div>
    )
  }
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <StatusBadge status={tests.status} />
        <span className="text-[13px]"><span className="font-semibold text-success">{tests.passed}</span> passed · <span className="font-semibold text-danger">{tests.failed}</span> failed · {tests.total} total</span>
      </div>
      {tests.compile_output && tests.status === 'compile_error' && <Pre tone="danger">{tests.compile_output}</Pre>}
      {tests.results.map((r, i) => (
        <details key={r.test_id} open={!r.passed && !r.hidden} className="rounded-md border border-line">
          <summary className="flex cursor-pointer items-center gap-2 px-3 py-2 text-[13px]">
            {r.passed ? <CheckCircle2 className="size-4 text-success" /> : <XCircle className="size-4 text-danger" />}
            Test {i + 1} {r.hidden && <Badge>Hidden</Badge>}
            <span className="ml-auto text-xs text-subtle">{r.status !== 'success' ? r.status.replace('_', ' ') + ' · ' : ''}{r.execution_time_ms} ms</span>
          </summary>
          {r.hidden ? <p className="border-t border-line px-3 py-2 text-xs text-muted">Hidden test — input and expected output are not shown.</p> : (
            <div className="grid gap-2 border-t border-line p-3 md:grid-cols-3">
              <div><p className="mb-1 text-xs text-muted">Input</p><Pre>{r.input}</Pre></div>
              <div><p className="mb-1 text-xs text-muted">Expected</p><Pre>{r.expected_output}</Pre></div>
              <div><p className="mb-1 text-xs text-muted">Your output</p><Pre tone={r.passed ? undefined : 'danger'}>{r.actual_output}{r.stderr ? `\n${r.stderr}` : ''}</Pre></div>
            </div>
          )}
        </details>
      ))}
    </div>
  )
}

function TerminalTab({ stdin, setStdin, onRun, running, log }) {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <div>
        <div className="mb-1 flex items-center justify-between"><p className="text-xs font-medium text-muted">Standard input (stdin)</p>
          <Button size="xs" variant="primary" icon={Play} loading={running} onClick={onRun}>Run with input</Button></div>
        <textarea value={stdin} onChange={(e) => setStdin(e.target.value)} rows={7} maxLength={16000} spellCheck={false}
          placeholder="Type the input your program reads…" className="w-full rounded-md border border-line bg-bg p-2.5 font-mono text-[12px] text-fg focus:border-accent focus:outline-none" />
      </div>
      <div>
        <p className="mb-1 text-xs font-medium text-muted">Execution log</p>
        <div className="h-[168px] overflow-auto rounded-md border border-line bg-bg p-2.5 font-mono text-[11.5px] leading-5">
          {log.length === 0 ? <span className="text-subtle">No executions yet this session.</span> : log.map((l, i) => (
            <div key={i}><span className="text-subtle">[{l.time}]</span> <span className="text-accent">{l.kind}</span> {l.language} → <span className={l.ok ? 'text-success' : 'text-warning'}>{l.status}</span>{l.detail ? ` · ${l.detail}` : ''}</div>
          ))}
        </div>
      </div>
    </div>
  )
}

function AnalysisTab({ analysis, onAnalyze, analyzing }) {
  if (!analysis) {
    return <EmptyState icon={ScanSearch} title="No analysis yet" description="Static analysis checks syntax and style without running your code."
      action={<Button size="sm" icon={ScanSearch} loading={analyzing} onClick={onAnalyze}>Analyze code</Button>} />
  }
  return (
    <div className="space-y-3 text-[13px]">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{analysis.summary}</span>
        {analysis.tools_used.map((t) => <Badge key={t} tone="accent">{t}</Badge>)}
        <Button size="xs" className="ml-auto" icon={ScanSearch} loading={analyzing} onClick={onAnalyze}>Re-analyze</Button>
      </div>
      {analysis.notes.map((n) => <p key={n} className="text-xs text-muted">ℹ {n}</p>)}
      {analysis.suggestions.length > 0 && (
        <div>
          <p className="mb-1 text-xs font-medium text-muted">Rule-based suggestions</p>
          <ul className="list-disc space-y-1 pl-5 text-muted">{analysis.suggestions.map((s) => <li key={s}>{s}</li>)}</ul>
        </div>
      )}
      {analysis.info.length > 0 && (
        <div>
          <p className="mb-1 text-xs font-medium text-muted">Style notes</p>
          <ul className="space-y-1 font-mono text-[12px] text-muted">{analysis.info.map((d, i) => <li key={i}>Ln {d.line}: {d.message}</li>)}</ul>
        </div>
      )}
      {!analysis.errors.length && !analysis.warnings.length && !analysis.info.length && <p className="text-success">✓ No issues found by static analysis.</p>}
    </div>
  )
}

export default function BottomPanel({
  tab, setTab, collapsed, setCollapsed, run, tests, analysis, diagnostics, problem, stdin, setStdin, onRun, running, log,
  onAnalyze, analyzing, onJump,
}) {
  const errCount = diagnostics.filter((d) => d.severity === 'error').length
  const tabs = [
    { id: 'output', label: 'Output', icon: SquareTerminal },
    { id: 'problems', label: 'Problems', icon: CircleAlert, count: diagnostics.length || null, countTone: errCount ? 'danger' : undefined },
    { id: 'tests', label: 'Test Cases', icon: FlaskConical, count: tests?.total ? `${tests.passed}/${tests.total}` : null },
    { id: 'terminal', label: 'Terminal', icon: TerminalSquare },
    { id: 'analysis', label: 'Analysis', icon: ScanSearch },
  ]
  return (
    <div className="flex h-full min-h-0 flex-col bg-surface">
      <div className="flex shrink-0 items-center justify-between border-b border-line pr-2">
        <Tabs tabs={tabs} value={tab} onChange={(t) => { setTab(t); setCollapsed(false) }} size="sm" className="px-1" />
        <button onClick={() => setCollapsed(!collapsed)} className="rounded p-1 text-muted hover:bg-surface-3 hover:text-fg cursor-pointer" aria-label={collapsed ? 'Expand panel' : 'Collapse panel'}>
          {collapsed ? <ChevronUp className="size-4" /> : <ChevronDown className="size-4" />}
        </button>
      </div>
      {!collapsed && (
        <div className="min-h-0 flex-1 overflow-y-auto p-3">
          {tab === 'output' && <OutputTab run={run} />}
          {tab === 'problems' && <ProblemsTab diagnostics={diagnostics} onJump={onJump} />}
          {tab === 'tests' && <TestsTab problem={problem} tests={tests} />}
          {tab === 'terminal' && <TerminalTab stdin={stdin} setStdin={setStdin} onRun={onRun} running={running} log={log} />}
          {tab === 'analysis' && <AnalysisTab analysis={analysis} onAnalyze={onAnalyze} analyzing={analyzing} />}
        </div>
      )}
    </div>
  )
}
