import { Component } from 'react'
import { AlertTriangle } from 'lucide-react'
import { Button } from './ui'

/** Catches render/lifecycle errors anywhere below so a single bad component
 *  never blanks the whole app (the "black screen" failure mode).
 *  Pass a changing `resetKey` (e.g. the route path) to auto-clear on navigation. */
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error, info) {
    console.error('Unhandled UI error:', error, info?.componentStack)
  }

  componentDidUpdate(prev) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) {
      this.setState({ error: null })
    }
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex min-h-full flex-col items-center justify-center gap-4 bg-bg p-6 text-center">
          <div className="rounded-full bg-danger-soft p-4"><AlertTriangle className="size-6 text-danger" /></div>
          <div>
            <h1 className="text-lg font-semibold">Something went wrong</h1>
            <p className="mt-1 max-w-md text-[13px] text-muted">
              {this.state.error.message || 'An unexpected error occurred while rendering this page.'}
            </p>
          </div>
          <div className="flex gap-2">
            <Button onClick={() => this.setState({ error: null })}>Try again</Button>
            <Button variant="primary" onClick={() => { window.location.href = '/' }}>Go home</Button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}