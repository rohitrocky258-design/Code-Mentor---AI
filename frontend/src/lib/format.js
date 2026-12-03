// Backend stores naive UTC timestamps; treat them as UTC.
export const parseDate = (s) => (s ? new Date(/[zZ]|[+-]\d\d:\d\d$/.test(s) ? s : `${s}Z`) : null)

export function timeAgo(s) {
  const d = parseDate(s)
  if (!d) return ''
  const sec = Math.round((Date.now() - d.getTime()) / 1000)
  if (sec < 60) return 'just now'
  const min = Math.round(sec / 60)
  if (min < 60) return `${min}m ago`
  const h = Math.round(min / 60)
  if (h < 24) return `${h}h ago`
  const days = Math.round(h / 24)
  if (days < 30) return `${days}d ago`
  return d.toLocaleDateString()
}

export const formatDateTime = (s) => parseDate(s)?.toLocaleString(undefined, {
  year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
}) ?? ''

export const STATUS_META = {
  accepted: { label: 'Accepted', tone: 'success' },
  wrong_answer: { label: 'Wrong Answer', tone: 'danger' },
  compile_error: { label: 'Compile Error', tone: 'danger' },
  runtime_error: { label: 'Runtime Error', tone: 'danger' },
  timeout: { label: 'Time Limit', tone: 'warning' },
  memory_limit_exceeded: { label: 'Memory Limit', tone: 'warning' },
  unavailable: { label: 'Not Executed', tone: 'neutral' },
  internal_error: { label: 'Sandbox Error', tone: 'warning' },
  success: { label: 'Success', tone: 'success' },
}

export const statusMeta = (s) => STATUS_META[s] || { label: s, tone: 'neutral' }

export const pct = (v) => (v === null || v === undefined ? '—' : `${Math.round(v)}%`)
