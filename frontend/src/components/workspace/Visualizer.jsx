import { Code2, Pause, Play, SkipBack, SkipForward, Terminal } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button, Modal, cx } from '../ui'

/** Step-by-step visual walkthrough of how the code executes. */
export default function Visualizer({ open, onClose, steps = [], finalOutput = '', language = 'python', onJumpLine }) {
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(false)

  useEffect(() => { if (open) { setIndex(0); setPlaying(false) } }, [open])
  useEffect(() => { if (steps.length) setIndex((i) => Math.min(i, steps.length - 1)) }, [steps.length])

  useEffect(() => {
    if (!playing || steps.length === 0) return
    if (index >= steps.length - 1) { setPlaying(false); return }
    const t = setTimeout(() => setIndex((i) => i + 1), 900)
    return () => clearTimeout(t)
  }, [playing, index, steps.length])

  const step = steps[index]
  const go = (i) => {
    const next = Math.min(Math.max(i, 0), steps.length - 1)
    setIndex(next)
    setPlaying(false)
    if (steps[next]?.line && onJumpLine) onJumpLine(steps[next].line)
  }

  return (
    <Modal open={open} onClose={onClose} title="Code visualization"
      footer={<Button size="sm" onClick={onClose}>Close</Button>}>
      {steps.length === 0 ? (
        <p className="text-[13px] text-muted">No steps to visualize yet.</p>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            <Button size="sm" icon={SkipBack} onClick={() => go(index - 1)} disabled={index === 0} aria-label="Previous step" />
            <Button size="sm" variant="primary" icon={playing ? Pause : Play}
              onClick={() => { if (index >= steps.length - 1) setIndex(0); setPlaying((p) => !p) }}
              aria-label={playing ? 'Pause' : 'Play'} />
            <Button size="sm" icon={SkipForward} onClick={() => go(index + 1)} disabled={index >= steps.length - 1} aria-label="Next step" />
            <span className="ml-2 text-xs tabular-nums text-muted">Step {index + 1} / {steps.length}</span>
          </div>

          <input type="range" min={0} max={steps.length - 1} value={index} onChange={(e) => go(Number(e.target.value))}
            className="w-full accent-[var(--c-accent)]" aria-label="Step slider" />

          <div className="rounded-lg border border-line bg-surface-2 p-3">
            <div className="mb-1 flex items-center gap-2 text-[11px] font-medium text-accent">
              <Code2 className="size-3.5" />
              {step.line ? `Line ${step.line}` : 'Step'}
              <span className="text-subtle">· {language}</span>
            </div>
            <p className="text-[13px] text-fg">{step.description}</p>
            {step.state && (
              <pre className="mt-2 overflow-x-auto rounded-md bg-surface p-2 text-[12px] text-muted">{step.state}</pre>
            )}
          </div>

          <div className="max-h-56 space-y-1 overflow-y-auto">
            {steps.map((s, i) => (
              <button key={i} onClick={() => go(i)}
                className={cx('flex w-full items-start gap-2 rounded-md px-2 py-1.5 text-left text-xs',
                  i === index ? 'bg-accent-soft text-fg' : 'text-muted hover:bg-surface-2 cursor-pointer')}>
                <span className="w-6 shrink-0 tabular-nums text-subtle">{i + 1}</span>
                <span className="flex-1">{s.description}</span>
                {s.line ? <span className="text-subtle">Ln {s.line}</span> : null}
              </button>
            ))}
          </div>

          <div className="rounded-lg border border-line bg-surface p-3">
            <p className="mb-1 flex items-center gap-1.5 text-[11px] font-medium text-muted"><Terminal className="size-3.5" />Final output</p>
            <pre className="overflow-x-auto text-[12.5px] text-fg">{finalOutput || '(no output)'}</pre>
          </div>
        </div>
      )}
    </Modal>
  )
}