import { Link } from 'react-router-dom'
import Logo from '../components/Logo'

export default function NotFound() {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 px-4 text-center">
      <Logo />
      <p className="font-mono text-5xl font-semibold text-accent">404</p>
      <p className="text-muted">This page doesn't exist — maybe it's an off-by-one error?</p>
      <Link to="/" className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover">Go home</Link>
    </div>
  )
}
