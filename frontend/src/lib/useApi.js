import { useCallback, useEffect, useRef, useState } from 'react'
import { apiError } from './api'

/** Small data-fetching hook: { data, error, loading, reload, setData }. */
export function useApi(fn, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const fnRef = useRef(fn)
  fnRef.current = fn
  // Tracks the latest request so a slow earlier request can't overwrite a newer one.
  const reqRef = useRef(0)
  const reload = useCallback(() => {
    const id = ++reqRef.current
    setState((s) => ({ ...s, loading: true, error: null }))
    return fnRef.current()
      .then((data) => { if (id === reqRef.current) setState({ data, error: null, loading: false }) })
      .catch((e) => { if (id === reqRef.current) setState({ data: null, error: apiError(e), loading: false }) })
  }, [])
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { reload() }, deps)
  const setData = useCallback((d) => setState((s) => ({ ...s, data: typeof d === 'function' ? d(s.data) : d })), [])
  return { ...state, reload, setData }
}