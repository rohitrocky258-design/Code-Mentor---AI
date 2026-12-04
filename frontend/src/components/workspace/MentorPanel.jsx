import {
  AlertTriangle, Bot, Bug, ChevronDown, Lightbulb, Lock, MessageSquareText, ScanSearch, Send, SkipForward,
  Sparkles, Trash2, UserCheck, X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import Markdown from '../Markdown'
import { Button, Modal, Notice, cx } from '../ui'

const LEVEL_NAMES = { 1: 'Gentle nudge', 2: 'Guided direction', 3: 'Detailed guidance', 4: 'Full solution' }
const STARTERS = [
  { label: 'Explain my code', kind: 'explain' },
  { label: 'Give me a hint', kind: 'hint' },
  { label: 'Find my logical error', kind: 'debug' },
  { label: 'Explain this error', kind: 'error' },
  { label: 'Improve my approach', kind: 'chat', text: 'How can I improve my approach? Point me in the right direction without giving me the answer.' },
]
export const EXPLAIN_FOCUS = [
  ['general', 'Explain this program'],
  ['line', 'What does this line do?'],
  ['function', 'Explain this function'],
  ['step_by_step', 'Step by step'],
  ['time_complexity', 'Time complexity'],
  ['space_complexity', 'Space complexity'],
  ['optimize', 'Can this be optimized?'],
  ['beginner', 'Beginner-friendly'],
]

function HintMeter({ level }) {
  return (
    <div className="flex items-center gap-1.5" title={level ? `Hint level ${Math.min(level, 3)}` : 'No hints yet'}>
      <span className="text-[11px] text-muted">Hint</span>
      {[1, 2, 3].map((i) => <span key={i} className={cx('h-1 w-4 rounded-full', level >= i ? (level === 4 ? 'bg-warning' : 'bg-accent') : 'bg-surface-3')} />)}
    </div>
  )
}

function Message({ m }) {
  if (m.role === 'user') {
    return <div className="ml-8 self-end rounded-lg rounded-br-sm bg-accent-soft px-3 py-2 text-[13px] whitespace-pre-wrap">{m.content}</div>
  }
  if (m.role === 'error') {
    return <Notice tone="danger" title={m.title || 'Mentor unavailable'}>{m.content}</Notice>
  }
  const lvl = m.hint_level
  const debug = m.meta?.debug
  return (
    <div className="mr-2 rounded-lg rounded-bl-sm border border-line bg-surface-2 px-3 py-2.5">
      {(lvl || m.meta?.mode) && (
        <p className={cx('mb-1 text-[11px] font-medium', lvl === 4 ? 'text-warning' : 'text-accent')}>
          {lvl ? (lvl === 4 ? 'Full solution' : `Level ${lvl} · ${LEVEL_NAMES[lvl]}`) : { explain: 'Code explanation', debug: 'Debugging', chat: 'Mentor' }[m.meta.mode] || 'Mentor'}
        </p>
      )}
      {debug ? (
        <div className="space-y-2.5">
          <Markdown>{debug.summary}</Markdown>
          {debug.issues.map((i, idx) => (
            <div key={idx} className="rounded-md border border-line bg-surface p-2.5 text-[12.5px]">
              <div className="mb-1 flex flex-wrap items-center gap-1.5">
                <span className="font-semibold">{i.error_type}</span>
                {i.line && <span className="text-subtle">line {i.line}</span>}
                <span className={cx('rounded px-1.5 py-0.5 text-[10px] font-medium', i.source === 'ai_suggestion' ? 'bg-warning-soft text-warning' : 'bg-success-soft text-success')}>
                  {i.source === 'ai_suggestion' ? 'AI suggestion' : `Actual · ${i.source.replace('_', ' ')}`}
                </span>
              </div>
              <Markdown>{`${i.explanation}\n\n**Why:** ${i.why_it_happened}\n\n**Fix:** ${i.suggested_fix}\n\n**Prevention:** ${i.prevention_tip}`}</Markdown>
            </div>
          ))}
        </div>
      ) : <Markdown>{m.content}</Markdown>}
      {m.meta?.next_suggested_action && (
        <p className="mt-2 border-t border-line pt-2 text-xs text-muted"><span className="font-medium text-fg">Next: </span>{m.meta.next_suggested_action}</p>
      )}
    </div>
  )
}

export default function MentorPanel({
  messages, busy, hintLevel, aiStatus, hasProblem, onHint, onNextHint, onSolution, onExplain, onExplainError, onDebug,
  onSend, onClear, onClose, onReview, onInjectBug, onTrace,
}) {
  const [text, setText] = useState('')
  const [confirm, setConfirm] = useState(false)
  const [focusMenu, setFocusMenu] = useState(false)
  const scrollRef = useRef(null)

  useEffect(() => { scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' }) }, [messages, busy])

  const send = () => {
    const t = text.trim()
    if (!t || busy) return
    onSend(t)
    setText('')
  }
  const starter = (s) => {
    if (s.kind === 'explain') onExplain('general')
    else if (s.kind === 'hint') onHint()
    else if (s.kind === 'debug') onDebug('Find the logical error in my code.')
    else if (s.kind === 'error') onExplainError()
    else onSend(s.text)
  }

  return (
    <div className="flex h-full min-h-0 flex-col bg-surface">
      <div className="flex h-10 shrink-0 items-center justify-between border-b border-line px-3">
        <span className="flex items-center gap-2 text-[13px] font-semibold"><Bot className="size-4 text-accent" />AI Mentor</span>
        <div className="flex items-center gap-2">
          <HintMeter level={hintLevel} />
          <button onClick={onClear} disabled={!messages.length || busy} className="rounded p-1 text-muted hover:bg-surface-3 hover:text-fg disabled:opacity-40 cursor-pointer" title="Clear conversation" aria-label="Clear conversation"><Trash2 className="size-3.5" /></button>
          {onClose && <button onClick={onClose} className="rounded p-1 text-muted hover:bg-surface-3 hover:text-fg cursor-pointer" aria-label="Hide mentor"><X className="size-3.5" /></button>}
        </div>
      </div>

      <div className="grid shrink-0 grid-cols-3 gap-1.5 border-b border-line p-2">
        <Button size="xs" icon={Lightbulb} onClick={() => onHint()} disabled={busy}>Get Hint</Button>
        <Button size="xs" icon={SkipForward} onClick={onNextHint} disabled={busy || !hintLevel || hintLevel >= 3} title={hintLevel >= 3 ? 'You are at the most detailed hint level' : ''}>Next Hint</Button>
        <Button size="xs" icon={Lock} onClick={() => setConfirm(true)} disabled={busy || !hasProblem} title={hasProblem ? '' : 'Pick a problem first'}>Solution</Button>
        <div className="relative">
          <Button size="xs" icon={MessageSquareText} className="w-full" onClick={() => setFocusMenu((o) => !o)} disabled={busy}>Explain <ChevronDown className="size-3" /></Button>
          {focusMenu && (
            <div className="absolute left-0 top-8 z-30 w-52 rounded-md border border-line bg-surface-2 py-1 shadow-xl" onMouseLeave={() => setFocusMenu(false)}>
              <p className="px-3 py-1 text-[10px] uppercase tracking-wider text-subtle">Uses your selection if any</p>
              {EXPLAIN_FOCUS.map(([id, label]) => (
                <button key={id} onClick={() => { setFocusMenu(false); onExplain(id) }} className="block w-full px-3 py-1.5 text-left text-xs hover:bg-surface-3 cursor-pointer">{label}</button>
              ))}
            </div>
          )}
        </div>
        <Button size="xs" icon={AlertTriangle} onClick={onExplainError} disabled={busy}>Explain Error</Button>
        <Button size="xs" icon={Bug} onClick={() => onDebug()} disabled={busy}>Debug</Button>
        <Button size="xs" icon={UserCheck} onClick={() => onReview?.()} disabled={busy || !onReview} title="Interviewer-style review of your solution">Review</Button>
        <Button size="xs" icon={Bug} onClick={() => onInjectBug?.()} disabled={busy || !onInjectBug} title="AI injects a subtle bug for you to fix">Inject Bug</Button>
        <Button size="xs" icon={ScanSearch} onClick={() => onTrace?.()} disabled={busy || !onTrace} title="Step-by-step execution trace">Trace</Button>
      </div>

      <div ref={scrollRef} className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-3">
        {aiStatus && !aiStatus.configured && (
          <Notice title="AI mentor not configured">{aiStatus.message} Running code, tests and static analysis still work.</Notice>
        )}
        {messages.length === 0 && (
          <div className="my-auto px-2 text-center">
            <Sparkles className="mx-auto size-6 text-accent" />
            <p className="mt-2 text-[13px] font-medium">Hi! I'm your programming mentor.</p>
            <p className="mt-1 text-xs text-muted">I'll guide you with hints instead of handing over answers. Try one of these:</p>
            <div className="mt-4 flex flex-wrap justify-center gap-1.5">
              {STARTERS.map((s) => (
                <button key={s.label} onClick={() => starter(s)} disabled={busy}
                  className="rounded-full border border-line px-3 py-1 text-xs text-muted hover:border-accent hover:text-fg disabled:opacity-50 cursor-pointer">{s.label}</button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => <Message key={m.id} m={m} />)}
        {busy && (
          <div className="flex items-center gap-1 self-start rounded-lg border border-line bg-surface-2 px-3 py-2.5" aria-label="Mentor is typing">
            {[0, 1, 2].map((i) => <span key={i} className="typing-dot size-1.5 rounded-full bg-muted" />)}
          </div>
        )}
      </div>

      <div className="shrink-0 border-t border-line p-2">
        <div className="flex items-end gap-2 rounded-md border border-line bg-surface-2 p-1.5 focus-within:border-accent">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
            rows={2}
            maxLength={4000}
            placeholder="Ask a question about your code…"
            className="max-h-32 min-h-[2.5rem] flex-1 resize-none bg-transparent px-1.5 py-1 text-[13px] text-fg placeholder:text-subtle focus:outline-none"
          />
          <Button size="sm" variant="primary" icon={Send} onClick={send} disabled={!text.trim() || busy} aria-label="Send" />
        </div>
        <p className="mt-1 px-1 text-[10px] text-subtle">Enter to send · Shift+Enter for a new line</p>
      </div>

      <Modal open={confirm} onClose={() => setConfirm(false)} title="Reveal the full solution?"
        footer={<><Button size="sm" onClick={() => setConfirm(false)}>Keep trying</Button><Button size="sm" variant="primary" onClick={() => { setConfirm(false); onSolution() }}>Show solution</Button></>}>
        <p className="text-[13px] text-muted">
          You'll learn more by working through the hints first{hintLevel ? ` (you're on level ${Math.min(hintLevel, 3)} of 3)` : ''}.
          If you're truly stuck, the mentor will show a complete solution and explain it step by step.
        </p>
      </Modal>
    </div>
  )
}
