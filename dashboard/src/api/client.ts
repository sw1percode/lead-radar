export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

const useFixtures = import.meta.env.VITE_USE_FIXTURES === '1'

/** GET `/api{path}`; with VITE_USE_FIXTURES=1 the answer comes from local fixtures instead. */
export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  if (useFixtures) {
    // A dynamic import keeps the fixtures out of the production bundle.
    const { fixtureGet } = await import('./fixtures')
    return fixtureGet(path) as T
  }
  const response = await fetch(`/api${path}`, { signal, headers: { Accept: 'application/json' } })
  if (!response.ok) {
    throw new ApiError(response.status, `GET /api${path} failed with ${response.status}`)
  }
  return (await response.json()) as T
}
