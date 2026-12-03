import { Link } from 'react-router-dom'

export function LogoMark({ className = 'size-7' }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <rect width="32" height="32" rx="7" fill="var(--c-accent)" />
      <path d="M12.5 10 7 16l5.5 6M19.5 10 25 16l-5.5 6" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export default function Logo({ to = '/', compact = false }) {
  return (
    <Link to={to} className="flex items-center gap-2.5 font-semibold tracking-tight">
      <LogoMark />
      {!compact && <span className="text-[15px]">CodeMentor <span className="text-accent">AI</span></span>}
    </Link>
  )
}
