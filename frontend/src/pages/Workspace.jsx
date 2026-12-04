import Editor from '@monaco-editor/react'
import {
  Bot, Copy, FlaskConical, MonitorPlay, PanelLeft, Play, RotateCcw, Save, ScanSearch, Send, ShieldAlert, ShieldCheck, WandSparkles,
} from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import { useSearchParams } from 'react-router-dom'
import BottomPanel from '../components/workspace/BottomPanel'
import LeftPanel from '../components/workspace/LeftPanel'
import MentorPanel from '../components/workspace/MentorPanel'
import Visualizer from '../components/workspace/Visualizer'
import { Button, Modal, Input, Tabs, cx } from '../components/ui'
import {
  analysisApi, apiError, dashboardApi, executionApi, mentorApi, problemsApi, snippetsApi, submissionsApi, systemApi,
} from '../lib/api'
import { useAuth } from '../lib/auth'
import { EXPLAIN_FOCUS } from '../components/workspace/MentorPanel'
import { LANGUAGES, STARTERS, languageLabel } from '../lib/languages'
import monaco from '../lib/monaco'
import { currentTheme } from '../lib/theme'

let msgSeq = 0
const mid = () => `local-${++msgSeq}`
const draftKey = (pid, lang) => `cm-draft:${pid || 'free'}:${lang}`
const readDraft = (pid, lang) => { try { return localStorage.getItem(draftKey(pid, lang)) } catch { return null } }
const writeDraft = (pid, lang, code) => { try { localStorage.setItem(draftKey(pid, lang), code) } catch { /* ignore */ } }

function useMediaQuery(q) {
  const [m, setM] = useState(() => window.matchMedia(q).matches)
  useEffect(() => {
    const mq = window.matchMedia(q)
    const fn = () => setM(mq.matches)
    mq.addEventListener('change', fn)
    return () => mq.removeEventListener('change', fn)
  }, [q])
  return m
}

function useDrag(onMove) {
  return useCallback((e) => {
    e.preventDefault()
    const move = (ev) => onMove(ev)
    const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); document.body.style.cursor = '' }
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', up)
  }, [onMove])
}

export default function Workspace({ mode = 'mentor' }) {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const isDesktop = useMediaQuery('(min-width: 1024px)')

  const [problemId, setProblemId] = useState(() => Number(params.get('problem')) || null)
  const [problem, setProblem] = useState(null)
  const [problems, setProblems] = useState(null)
  const [language, setLanguage] = useState(user?.preferred_language || 'python')
  const [code, setCode] = useState('')
  const [stdin, setStdin] = useState('')
  const [runtimes, setRuntimes] = useState(null)

  const [run, setRun] = useState(null)
  const [tests, setTests] = useState(null)
  const [analysis, setAnalysis] = useState(null)
  const [diagnostics, setDiagnostics] = useState([])
  const [execLog, setExecLog] = useState([])
  const [busyAction, setBusyAction] = useState(null)

  const [sessionId, setSessionId] = useState(() => Number(params.get('session')) || null)
  const [messages, setMessages] = useState([])
  const [hintLevel, setHintLevel] = useState(0)
  const [mentorBusy, setMentorBusy] = useState(false)
  const [aiStatus, setAiStatus] = useState(null)
  const [sessions, setSessions] = useState(null)
  const [snippets, setSnippets] = useState(null)
  const [submissions, setSubmissions] = useState(null)

  const [leftTab, setLeftTab] = useState(problemId ? 'problem' : 'browse')
  const [showLeft, setShowLeft] = useState(true)
  const [showMentor, setShowMentor] = useState(mode === 'mentor')
  const [bottomTab, setBottomTab] = useState('output')
  const [bottomCollapsed, setBottomCollapsed] = useState(false)
  const [bottomHeight, setBottomHeight] = useState(260)
  const [rightWidth, setRightWidth] = useState(360)
  const [mobileView, setMobileView] = useState('code')
  const [saveOpen, setSaveOpen] = useState(false)
  const [snippetTitle, setSnippetTitle] = useState('')
  const [visOpen, setVisOpen] = useState(false)
  const [visual, setVisual] = useState(null)

  const editorRef = useRef(null)
  const lastEditRef = useRef(0)
  const centerRef = useRef(null)
  const lastExecRef = useRef(null)

  // ------------------------------------------------------------- data loading
  useEffect(() => {
    problemsApi.list().then(setProblems).catch(() => setProblems([]))
    systemApi.runtimes().then(setRuntimes).catch(() => setRuntimes(null))
    mentorApi.status().then(setAiStatus).catch(() => {})
    mentorApi.sessions().then(setSessions).catch(() => setSessions([]))
    snippetsApi.list().then(setSnippets).catch(() => setSnippets([]))
  }, [])

  useEffect(() => { setShowMentor(mode === 'mentor') }, [mode])

  const refreshSubmissions = useCallback(() => {
    submissionsApi.list({ limit: 15, ...(problemId ? { problem_id: problemId } : {}) })
      .then((r) => setSubmissions(r.items)).catch(() => setSubmissions([]))
  }, [problemId])
  useEffect(refreshSubmissions, [refreshSubmissions])

  useEffect(() => {
    if (!problemId) { setProblem(null); return }
    problemsApi.get(problemId).then((p) => { setProblem(p); setStdin(p.sample_input) })
      .catch((e) => { toast.error(apiError(e).message); setProblemId(null) })
  }, [problemId])

  // load a session given in the URL
  useEffect(() => {
    const sid = Number(params.get('session'))
    if (!sid) return
    mentorApi.session(sid).then((s) => {
      setSessionId(s.id)
      setMessages(s.messages)
      setHintLevel(s.current_hint_level)
      if (s.problem_id && s.problem_id !== problemId) setProblemId(s.problem_id)
      setShowMentor(true)
    }).catch(() => toast.error('Could not load that mentor session'))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // code drafts per (problem, language)
  useEffect(() => {
    setCode(readDraft(problemId, language) ?? STARTERS[language])
  }, [problemId, language])

  // coding-time heartbeat: counts only when the user edited in the last 2 minutes and the tab is visible
  useEffect(() => {
    const t = setInterval(() => {
      if (!document.hidden && Date.now() - lastEditRef.current < 120000) {
        dashboardApi.logActivity({ activity_type: 'coding', duration: 60, detail: language }).catch(() => {})
      }
    }, 60000)
    return () => clearInterval(t)
  }, [language])

  // monaco error markers from real diagnostics
  useEffect(() => {
    const model = editorRef.current?.getModel()
    if (!model) return
    monaco.editor.setModelMarkers(model, 'codementor', diagnostics.filter((d) => d.line).map((d) => ({
      startLineNumber: d.line, endLineNumber: d.line, startColumn: d.column || 1,
      endColumn: d.column ? d.column + 1 : model.getLineMaxColumn(Math.min(d.line, model.getLineCount())),
      message: `${d.message} [${d.source}]`,
      severity: d.severity === 'error' ? monaco.MarkerSeverity.Error : d.severity === 'warning' ? monaco.MarkerSeverity.Warning : monaco.MarkerSeverity.Info,
    })))
  }, [diagnostics, code])

  const runtime = useMemo(() => runtimes?.languages.find((l) => l.language === language), [runtimes, language])

  // ------------------------------------------------------------- helpers
  const onCodeChange = (v) => {
    const val = v ?? ''
    setCode(val)
    writeDraft(problemId, language, val)
    lastEditRef.current = Date.now()
  }

  const selectProblem = (id) => {
    setProblemId(id)
    setSessionId(null); setMessages([]); setHintLevel(0)
    setRun(null); setTests(null); setAnalysis(null); setDiagnostics([]); lastExecRef.current = null
    setLeftTab('problem')
    setParams(id ? { problem: String(id) } : {}, { replace: true })
    if (!isDesktop) setMobileView('problem')
  }

  const logExec = (kind, status, detail) => setExecLog((l) => [...l.slice(-40), {
    time: new Date().toLocaleTimeString(), kind, language, status, detail, ok: ['success', 'accepted'].includes(status),
  }])

  const jumpTo = (line, column) => {
    const doJump = () => {
      const ed = editorRef.current
      if (!ed || !line) return
      ed.setPosition({ lineNumber: line, column: column || 1 })
      ed.revealLineInCenter(line)
      ed.focus()
    }
    // On mobile the editor is hidden (display:none) unless the Code tab is active,
    // and a hidden Monaco can't take focus/cursor — switch first, then jump.
    if (!isDesktop && mobileView !== 'code') {
      setMobileView('code')
      setTimeout(doJump, 80)
    } else {
      doJump()
    }
  }

  const showBottom = (tab) => { setBottomTab(tab); setBottomCollapsed(false); if (!isDesktop) setMobileView('output') }

  // ------------------------------------------------------------- execution
  const doRun = async () => {
    setBusyAction('run')
    try {
      const r = await executionApi.run({ code, language, stdin })
      setRun(r)
      setDiagnostics(r.diagnostics || [])
      lastExecRef.current = { status: r.status, exit_code: r.exit_code, stdout: r.stdout, stderr: r.stderr || r.compile_output }
      logExec('run', r.status, r.executed ? `${r.execution_time_ms} ms` : 'not executed')
      showBottom('output')
      if (r.status === 'unavailable') toast.error('Execution is unavailable on this server')
    } catch (e) { toast.error(apiError(e).message) } finally { setBusyAction(null) }
  }

  const applyTests = (t, kind) => {
    setTests(t)
    setDiagnostics(t.diagnostics || [])
    const firstFail = t.results?.find((r) => !r.passed && !r.hidden)
    lastExecRef.current = {
      status: t.status,
      tests_summary: `${t.passed}/${t.total} tests passed (${t.status}).` + (firstFail
        ? ` First failing visible test: input=${JSON.stringify(firstFail.input)} expected=${JSON.stringify(firstFail.expected_output)} got=${JSON.stringify(firstFail.actual_output)}` : ''),
      stderr: t.compile_output || firstFail?.stderr || '',
    }
    logExec(kind, t.status, t.executed ? `${t.passed}/${t.total} passed` : 'not executed')
    showBottom(t.status === 'compile_error' ? 'problems' : 'tests')
  }

  const doRunTests = async () => {
    if (!problem) return
    setBusyAction('tests')
    try {
      const t = await executionApi.runTests({ code, language, problem_id: problem.id })
      applyTests(t, 'tests')
      if (t.status === 'unavailable') toast.error('Execution is unavailable on this server')
    } catch (e) { toast.error(apiError(e).message) } finally { setBusyAction(null) }
  }

  const doSubmit = async () => {
    if (!problem) {
      toast('Pick a practice problem first — Submit needs test cases to grade your code.')
      setLeftTab('browse')
      setShowLeft(true)
      if (!isDesktop) setMobileView('problem')
      return
    }
    setBusyAction('submit')
    try {
      const s = await submissionsApi.create({ code, language, problem_id: problem.id })
      applyTests(s.results, 'submit')
      if (s.execution_status === 'accepted') toast.success(`Accepted! All ${s.tests_total} tests passed.`)
      else if (s.execution_status === 'unavailable') toast.error('Saved, but not executed — the sandbox is unavailable, so it will not count toward progress.')
      else toast(`${s.tests_passed}/${s.tests_total} tests passed. Try a hint!`, { icon: '🧪' })
      refreshSubmissions()
      problemsApi.list().then(setProblems).catch(() => {})
      problemsApi.get(problem.id).then(setProblem).catch(() => {})
    } catch (e) { toast.error(apiError(e).message) } finally { setBusyAction(null) }
  }

  const doAnalyze = async () => {
    setBusyAction('analyze')
    try {
      const a = await analysisApi.analyze({ code, language })
      setAnalysis(a)
      setDiagnostics([...a.errors, ...a.warnings])
      showBottom(a.errors.length || a.warnings.length ? 'problems' : 'analysis')
    } catch (e) { toast.error(apiError(e).message) } finally { setBusyAction(null) }
  }

  // ------------------------------------------------------------- editor actions
  const doFormat = async () => {
    const ed = editorRef.current
    if (!ed) return
    if (language === 'javascript') {
      await ed.getAction('editor.action.formatDocument')?.run()
      toast.success('Formatted')
      return
    }
    const tidied = code.split('\n').map((l) => l.replace(/\t/g, '    ').replace(/\s+$/, '')).join('\n').replace(/\n{3,}/g, '\n\n').replace(/\s*$/, '\n')
    ed.setValue(tidied)
    toast.success(`Tidied whitespace (full auto-format is available for JavaScript)`)
  }
  const doCopy = async () => {
    try { await navigator.clipboard.writeText(code); toast.success('Code copied') } catch { toast.error('Clipboard not available') }
  }
  const doReset = () => {
    if (!window.confirm('Reset the editor to the starter template? Your current draft will be lost.')) return
    editorRef.current?.setValue(STARTERS[language])
    setDiagnostics([])
  }
  const openSave = () => { setSnippetTitle(problem ? `${problem.title} (${languageLabel(language)})` : `Snippet ${new Date().toLocaleString()}`); setSaveOpen(true) }
  const doSave = async () => {
    try {
      const s = await snippetsApi.create({ title: snippetTitle.trim() || 'Untitled', language, code, problem_id: problem?.id ?? null })
      setSnippets((l) => [s, ...(l || [])])
      setSaveOpen(false)
      toast.success('Snippet saved')
    } catch (e) { toast.error(apiError(e).message) }
  }

  // ------------------------------------------------------------- mentor
  const mentorContext = () => ({
    code, language, problem_id: problem?.id ?? null,
    diagnostics: diagnostics.slice(0, 50).map((d) => ({ line: d.line, column: d.column, severity: d.severity, message: String(d.message).slice(0, 2000), source: d.source })),
    execution: lastExecRef.current && Object.fromEntries(Object.entries(lastExecRef.current)
      .map(([k, v]) => [k, typeof v === 'string' ? v.slice(0, k === 'tests_summary' ? 1900 : 4000) : v])),
  })

  const pushError = (e) => {
    const err = apiError(e)
    setMessages((m) => [...m, { id: mid(), role: 'error', content: err.message, title: err.code === 'AI_NOT_CONFIGURED' ? 'AI mentor not configured' : undefined }])
  }

  const ensureSession = async () => {
    if (sessionId) return sessionId
    const s = await mentorApi.createSession({ title: problem?.title || 'Free coding session', language, problem_id: problem?.id ?? null })
    setSessionId(s.id)
    setSessions((l) => [s, ...(l || [])])
    return s.id
  }

  const openMentor = () => { setShowMentor(true); if (!isDesktop) setMobileView('mentor') }

  const ask = async (action, question = '', extra = {}) => {
    openMentor()
    const label = { hint: '💡 Get Hint', next_hint: '➡️ Next Hint', solution: '🔓 Show Solution' }[action]
    setMessages((m) => [...m, { id: mid(), role: 'user', content: question || label }])
    setMentorBusy(true)
    try {
      const r = await mentorApi.ask({ ...mentorContext(), action, question, session_id: sessionId, ...extra })
      if (!sessionId) mentorApi.sessions().then(setSessions).catch(() => {})
      setSessionId(r.session_id)
      if (r.hint_level) setHintLevel(r.hint_level)
      setMessages((m) => [...m, { id: r.message_id, role: 'assistant', content: r.response, hint_level: r.hint_level,
        meta: { mode: r.mode, next_suggested_action: r.next_suggested_action } }])
    } catch (e) { pushError(e) } finally { setMentorBusy(false) }
  }

  const explain = async (focus) => {
    openMentor()
    const ed = editorRef.current
    const sel = ed?.getSelection()
    const selection = sel && !sel.isEmpty() ? ed.getModel().getValueInRange(sel) : null
    const focusLabel = EXPLAIN_FOCUS.find(([id]) => id === focus)?.[1] || 'Explain'
    setMessages((m) => [...m, { id: mid(), role: 'user', content: `🔍 ${focusLabel}${selection ? ' (selected code)' : ''}` }])
    setMentorBusy(true)
    try {
      const sid = await ensureSession()
      const r = await mentorApi.explain({ code, language, selection, focus, problem_id: problem?.id ?? null, session_id: sid })
      const extra = [r.time_complexity && `**Time complexity:** ${r.time_complexity}`, r.space_complexity && `**Space complexity:** ${r.space_complexity}`].filter(Boolean).join('\n\n')
      setMessages((m) => [...m, { id: mid(), role: 'assistant', content: r.response + (extra ? `\n\n${extra}` : ''), meta: { mode: 'explain', next_suggested_action: r.next_suggested_action } }])
    } catch (e) { pushError(e) } finally { setMentorBusy(false) }
  }

  const debug = async (question = '') => {
    openMentor()
    setMessages((m) => [...m, { id: mid(), role: 'user', content: question || '🐞 Debug my code' }])
    setMentorBusy(true)
    try {
      const sid = await ensureSession()
      const ctx = mentorContext()
      const r = await mentorApi.debug({ code, language, problem_id: ctx.problem_id, diagnostics: ctx.diagnostics,
        execution: ctx.execution, question, session_id: sid, collect_diagnostics: true })
      setDiagnostics(r.actual_diagnostics)
      if (r.evidence?.static_analysis) setAnalysis(r.evidence.static_analysis)
      if (r.evidence?.tests) setTests(r.evidence.tests)
      if (r.evidence?.execution && !r.evidence?.tests) setRun(r.evidence.execution)
      if (r.execution_context) lastExecRef.current = r.execution_context
      if (r.ai) {
        setMessages((m) => [...m, { id: mid(), role: 'assistant', content: r.ai.summary, meta: { mode: 'debug', debug: r.ai, next_suggested_action: r.ai.next_suggested_action } }])
      } else {
        setMessages((m) => [...m, { id: mid(), role: 'error', title: 'AI explanation unavailable', content: `${r.ai_error?.message} The real diagnostics were collected — see the Problems tab.` }])
        showBottom('problems')
      }
    } catch (e) { pushError(e) } finally { setMentorBusy(false) }
  }

  const explainError = () => {
    if (!diagnostics.some((d) => d.severity === 'error') && !lastExecRef.current) {
      debug('Explain this error. (I have not run the code yet — please check it.)')
    } else debug('Explain this error in simple terms and tell me why it happened.')
  }

  const review = async () => {
    openMentor()
    setMessages((m) => [...m, { id: mid(), role: 'user', content: '🧑‍💼 Review my solution' }])
    setMentorBusy(true)
    try {
      const sid = await ensureSession()
      const ctx = mentorContext()
      const r = await mentorApi.review({ code, language, problem_id: ctx.problem_id, session_id: sid, execution: ctx.execution })
      const lines = [r.summary]
      if (r.strengths?.length) lines.push('**Strengths:**\n' + r.strengths.map((x) => `- ${x}`).join('\n'))
      if (r.concerns?.length) lines.push('**Concerns:**\n' + r.concerns.map((x) => `- ${x}`).join('\n'))
      lines.push(`**Complexity:** ${r.complexity}`)
      lines.push(`**Follow-up:** ${r.interview_question}`)
      lines.push(`**Understanding check:** ${r.understanding_check}`)
      setMessages((m) => [...m, { id: mid(), role: 'assistant', content: lines.join('\n\n'), meta: { mode: 'review' } }])
    } catch (e) { pushError(e) } finally { setMentorBusy(false) }
  }

  const injectBug = async () => {
    openMentor()
    setMessages((m) => [...m, { id: mid(), role: 'user', content: '🐞 Inject a bug for me to fix' }])
    setMentorBusy(true)
    try {
      const sid = await ensureSession()
      const ctx = mentorContext()
      const r = await mentorApi.injectBug({ code, language, problem_id: ctx.problem_id, session_id: sid })
      setMessages((m) => [...m, { id: mid(), role: 'assistant',
        content: `**Bug category:** ${r.category}\n\n${r.bug_hint}\n\n\`\`\`${language}\n${r.buggy_code}\n\`\`\``,
        meta: { mode: 'inject_bug' } }])
      toast('A subtle bug was injected — find and fix it, then run the tests.')
    } catch (e) { pushError(e) } finally { setMentorBusy(false) }
  }

  const traceCode = async () => {
    openMentor()
    setMessages((m) => [...m, { id: mid(), role: 'user', content: '🔎 Trace my code' }])
    setMentorBusy(true)
    try {
      const sid = await ensureSession()
      const ctx = mentorContext()
      const r = await mentorApi.trace({ code, language, problem_id: ctx.problem_id, session_id: sid })
      const lines = r.steps.map((st, i) => `${i + 1}. Ln ${st.line || '?'}: ${st.description} → \`${st.state}\``)
      lines.push(`**Final output:** \`${r.final_output}\``)
      setMessages((m) => [...m, { id: mid(), role: 'assistant', content: lines.join('\n'), meta: { mode: 'trace' } }])
    } catch (e) { pushError(e) } finally { setMentorBusy(false) }
  }

  const visualize = async () => {
    setBusyAction('visual')
    try {
      const sid = await ensureSession()
      const ctx = mentorContext()
      const r = await mentorApi.trace({ code, language, problem_id: ctx.problem_id, session_id: sid })
      setVisual({ steps: r.steps || [], final_output: r.final_output || '' })
      setVisOpen(true)
    } catch (e) { pushError(e) } finally { setBusyAction(null) }
  }

  const clearConversation = async () => {
    if (sessionId) { try { await mentorApi.clearSession(sessionId) } catch (e) { toast.error(apiError(e).message); return } }
    setMessages([]); setHintLevel(0)
  }

  const openSession = async (s) => {
    try {
      const d = await mentorApi.session(s.id)
      if (d.problem_id !== (problem?.id ?? null)) {
        setProblemId(d.problem_id)
        setParams(d.problem_id ? { problem: String(d.problem_id), session: String(d.id) } : { session: String(d.id) }, { replace: true })
      }
      setSessionId(d.id); setMessages(d.messages); setHintLevel(d.current_hint_level)
      openMentor()
    } catch (e) { toast.error(apiError(e).message) }
  }

  // ------------------------------------------------------------- layout
  const dragBottom = useDrag(useCallback((ev) => {
    const rect = centerRef.current?.getBoundingClientRect()
    if (!rect) return
    setBottomHeight(Math.min(Math.max(rect.bottom - ev.clientY, 120), rect.height - 160))
  }, []))
  const dragRight = useDrag(useCallback((ev) => {
    setRightWidth(Math.min(Math.max(window.innerWidth - ev.clientX, 300), 640))
  }, []))

  const runAvailable = runtime ? runtime.available : true
  const toolbar = (
    <div className="flex shrink-0 flex-wrap items-center gap-1.5 border-b border-line bg-surface px-2 py-1.5">
      {isDesktop && <button onClick={() => setShowLeft((s) => !s)} className={cx('rounded p-1.5 hover:bg-surface-3 cursor-pointer', showLeft ? 'text-fg' : 'text-muted')} aria-label="Toggle navigation panel"><PanelLeft className="size-4" /></button>}
      <select value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Programming language"
        className="h-8 rounded-md border border-line bg-surface-2 px-2 text-[13px] focus:border-accent focus:outline-none cursor-pointer">
        {LANGUAGES.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
      </select>
      {runtime && (
        <span title={runtime.reason} className={cx('hidden items-center gap-1 rounded px-1.5 py-1 text-[11px] sm:inline-flex', runAvailable ? 'text-success' : 'bg-warning-soft text-warning')}>
          {runAvailable ? <ShieldCheck className="size-3.5" /> : <ShieldAlert className="size-3.5" />}{runAvailable ? 'Sandbox ready' : 'Execution unavailable'}
        </span>
      )}
      <div className="mx-1 hidden h-5 w-px bg-line sm:block" />
      <Button size="sm" icon={WandSparkles} variant="ghost" onClick={doFormat} title="Format code" aria-label="Format code" />
      <Button size="sm" icon={Copy} variant="ghost" onClick={doCopy} title="Copy code" aria-label="Copy code" />
      <Button size="sm" icon={RotateCcw} variant="ghost" onClick={doReset} title="Reset to starter code" aria-label="Reset code" />
      <Button size="sm" icon={Save} variant="ghost" onClick={openSave} title="Save snippet" aria-label="Save code" />
      <div className="ml-auto flex flex-wrap items-center gap-1.5">
        <Button size="sm" icon={ScanSearch} onClick={doAnalyze} loading={busyAction === 'analyze'} disabled={!!busyAction}>Analyze</Button>
        <Button size="sm" icon={Play} onClick={doRun} loading={busyAction === 'run'} disabled={!!busyAction}>Run</Button>
        {problem && <Button size="sm" icon={FlaskConical} onClick={doRunTests} loading={busyAction === 'tests'} disabled={!!busyAction}>Tests</Button>}
        {problem && <Button size="sm" icon={MonitorPlay} onClick={visualize} loading={busyAction === 'visual'} disabled={!!busyAction} title="See a step-by-step visual walkthrough of your code">Visualize</Button>}
        <Button size="sm" variant="primary" icon={Send} onClick={doSubmit} loading={busyAction === 'submit'} disabled={!!busyAction} title={problem ? 'Submit for grading' : 'Pick a problem to submit'}>Submit</Button>
        {isDesktop && !showMentor && <Button size="sm" icon={Bot} onClick={() => setShowMentor(true)}>Mentor</Button>}
      </div>
    </div>
  )

  const editor = (
    <div className="min-h-0 flex-1">
      <Editor
        height="100%"
        language={LANGUAGES.find((l) => l.id === language)?.monaco}
        value={code}
        onChange={onCodeChange}
        theme={currentTheme() === 'light' ? 'vs' : 'codementor-dark'}
        onMount={(ed) => { editorRef.current = ed }}
        loading={<div className="p-4 text-xs text-muted">Loading editor…</div>}
        options={{
          fontSize: 13.5, fontFamily: 'JetBrains Mono, ui-monospace, monospace', fontLigatures: true, minimap: { enabled: false },
          scrollBeyondLastLine: false, tabSize: 4, automaticLayout: true, padding: { top: 12 }, renderLineHighlight: 'line',
          smoothScrolling: true, lineNumbersMinChars: 3, wordWrap: 'on',
        }}
      />
    </div>
  )

  const bottom = (
    <BottomPanel tab={bottomTab} setTab={setBottomTab} collapsed={bottomCollapsed} setCollapsed={setBottomCollapsed}
      run={run} tests={tests} analysis={analysis} diagnostics={diagnostics} problem={problem} stdin={stdin} setStdin={setStdin}
      onRun={doRun} running={busyAction === 'run'} log={execLog} onAnalyze={doAnalyze} analyzing={busyAction === 'analyze'} onJump={jumpTo} />
  )

  const left = (
    <LeftPanel tab={leftTab} setTab={setLeftTab} problem={problem} problems={problems} onPick={selectProblem}
      snippets={snippets} onSaveSnippet={openSave}
      onLoadSnippet={(s) => { setLanguage(s.language); setTimeout(() => editorRef.current?.setValue(s.code), 0); if (!isDesktop) setMobileView('code'); toast.success(`Loaded “${s.title}”`) }}
      onDeleteSnippet={async (s) => { try { await snippetsApi.remove(s.id); setSnippets((l) => l.filter((x) => x.id !== s.id)) } catch (e) { toast.error(apiError(e).message) } }}
      sessions={sessions} submissions={submissions} onOpenSession={openSession} currentSessionId={sessionId}
      onClose={isDesktop ? () => setShowLeft(false) : undefined} />
  )

  const mentor = (
    <MentorPanel messages={messages} busy={mentorBusy} hintLevel={hintLevel} aiStatus={aiStatus} hasProblem={!!problem}
      onHint={() => ask('hint')} onNextHint={() => ask('next_hint')} onSolution={() => ask('solution', '', { confirm_solution: true })}
      onExplain={explain} onExplainError={explainError} onDebug={debug} onSend={(t) => ask('chat', t)} onClear={clearConversation}
      onReview={review} onInjectBug={injectBug} onTrace={traceCode}
      onClose={isDesktop ? () => setShowMentor(false) : undefined} />
  )

  const saveModal = (
    <Modal open={saveOpen} onClose={() => setSaveOpen(false)} title="Save snippet"
      footer={<><Button size="sm" onClick={() => setSaveOpen(false)}>Cancel</Button><Button size="sm" variant="primary" onClick={doSave}>Save</Button></>}>
      <Input label="Title" value={snippetTitle} onChange={(e) => setSnippetTitle(e.target.value)} maxLength={200} autoFocus
        onKeyDown={(e) => e.key === 'Enter' && doSave()} />
    </Modal>
  )

  const visualizer = (
    <Visualizer open={visOpen} onClose={() => setVisOpen(false)} steps={visual?.steps || []}
      finalOutput={visual?.final_output || ''} language={language} onJumpLine={jumpTo} />
  )

  if (!isDesktop) {
    return (
      <div className="flex h-full flex-col">
        <div className="shrink-0 border-b border-line bg-surface px-1">
          <Tabs value={mobileView} onChange={setMobileView} tabs={[
            { id: 'problem', label: 'Problem' }, { id: 'code', label: 'Code' }, { id: 'output', label: 'Output' }, { id: 'mentor', label: 'Mentor' },
          ]} />
        </div>
        <div className="min-h-0 flex-1">
          {mobileView === 'problem' && left}
          <div className={cx('h-full flex-col', mobileView === 'code' ? 'flex' : 'hidden')}>{toolbar}{editor}</div>
          {mobileView === 'output' && <div className="flex h-full flex-col">{toolbar}<div className="min-h-0 flex-1">{bottom}</div></div>}
          {mobileView === 'mentor' && mentor}
        </div>
        {saveModal}
        {visualizer}
      </div>
    )
  }

  return (
    <div className="flex h-full min-h-0">
      {showLeft && <div className="w-64 shrink-0 border-r border-line xl:w-72">{left}</div>}
      <div ref={centerRef} className="flex min-w-0 flex-1 flex-col">
        {toolbar}
        {editor}
        {!bottomCollapsed && <div onPointerDown={dragBottom} className="h-1 shrink-0 cursor-row-resize bg-line hover:bg-accent" role="separator" aria-label="Resize output panel" />}
        <div className="shrink-0 border-t border-line" style={{ height: bottomCollapsed ? 36 : bottomHeight }}>{bottom}</div>
      </div>
      {showMentor && (
        <>
          <div onPointerDown={dragRight} className="w-1 shrink-0 cursor-col-resize bg-line hover:bg-accent" role="separator" aria-label="Resize mentor panel" />
          <div className="shrink-0" style={{ width: rightWidth }}>{mentor}</div>
        </>
      )}
      {saveModal}
      {visualizer}
    </div>
  )
}
