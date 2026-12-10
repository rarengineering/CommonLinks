const API_BASE = '/api/v1'

/** An error response from the API, with the message from its `detail` field. */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

/**
 * Calls the API and returns the parsed JSON body.
 * The auth cookie is sent automatically because frontend and API share one origin.
 */
export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const sendsJson = typeof init.body === 'string'
  if (sendsJson) headers.set('Content-Type', 'application/json')

  const response = await fetch(`${API_BASE}${path}`, { ...init, headers })

  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response))
  }
  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json()
    const detail = (body as { detail?: unknown }).detail
    if (typeof detail === 'string') return detail
    // FastAPI validation errors: [{ loc, msg, ... }, ...]
    if (Array.isArray(detail)) {
      return detail.map((item: { msg?: string }) => item.msg ?? '').join(', ')
    }
  } catch {
    // Body is not JSON; fall through.
  }
  return `Anfrage fehlgeschlagen (${response.status})`
}
