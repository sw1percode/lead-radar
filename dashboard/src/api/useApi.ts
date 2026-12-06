import { useEffect, useState } from 'react'
import { getJson } from './client'

export type Resource<T> =
  { status: 'loading' } | { status: 'error'; message: string } | { status: 'ok'; data: T }

export function useApi<T>(path: string): Resource<T> {
  const [state, setState] = useState<{ path: string; resource: Resource<T> }>({
    path,
    resource: { status: 'loading' },
  })

  useEffect(() => {
    const controller = new AbortController()
    getJson<T>(path, controller.signal).then(
      (data) => setState({ path, resource: { status: 'ok', data } }),
      (error: unknown) => {
        if (controller.signal.aborted) return
        const message = error instanceof Error ? error.message : 'Request failed'
        setState({ path, resource: { status: 'error', message } })
      },
    )
    return () => controller.abort()
  }, [path])

  // A result for a previous path must not show while the new one loads.
  return state.path === path ? state.resource : { status: 'loading' }
}
