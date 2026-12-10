/**
 * Checks in the browser whether links are reachable.
 *
 * Limitation: because of CORS the browser cannot read the HTTP status of other
 * sites. A `no-cors` request only tells us whether the server answered at all.
 * A 404 page therefore counts as "online".
 */
import { reactive } from 'vue'
import type { LinkStatus } from '@/types'

export const CHECK_TIMEOUT_MS = 5000
export const CACHE_TTL_MS = 5 * 60 * 1000
export const MAX_PARALLEL_CHECKS = 6
const CACHE_PREFIX = 'linkStatus:'

interface CachedStatus {
  status: LinkStatus
  checkedAt: number
}

/** One request to `url`. Never throws. */
export async function checkUrl(url: string, timeoutMs = CHECK_TIMEOUT_MS): Promise<LinkStatus> {
  // An https page may not request http URLs (mixed content): we cannot tell.
  if (window.location.protocol === 'https:' && url.toLowerCase().startsWith('http:')) {
    return 'unknown'
  }

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    await fetch(url, {
      method: 'HEAD',
      mode: 'no-cors',
      cache: 'no-store',
      credentials: 'omit',
      signal: controller.signal,
    })
    return 'online'
  } catch {
    return 'offline'
  } finally {
    clearTimeout(timer)
  }
}

export function readCache(url: string, now = Date.now()): LinkStatus | null {
  const raw = sessionStorage.getItem(CACHE_PREFIX + url)
  if (!raw) return null
  try {
    const cached = JSON.parse(raw) as CachedStatus
    return now - cached.checkedAt < CACHE_TTL_MS ? cached.status : null
  } catch {
    return null
  }
}

export function writeCache(url: string, status: LinkStatus, now = Date.now()): void {
  const entry: CachedStatus = { status, checkedAt: now }
  sessionStorage.setItem(CACHE_PREFIX + url, JSON.stringify(entry))
}

/** Run `task` for every item, at most `limit` at a time. */
export async function runWithLimit<T>(
  items: T[],
  limit: number,
  task: (item: T) => Promise<void>,
): Promise<void> {
  const queue = [...items]
  const workers = Array.from({ length: Math.min(limit, queue.length) }, async () => {
    for (let item = queue.shift(); item !== undefined; item = queue.shift()) {
      await task(item)
    }
  })
  await Promise.all(workers)
}

// Shared by all components, so each URL is checked only once per page.
const statuses = reactive<Record<string, LinkStatus>>({})

export function useLinkStatus() {
  async function checkAll(urls: string[], options: { force?: boolean } = {}): Promise<void> {
    const toCheck: string[] = []
    for (const url of new Set(urls)) {
      const cached = options.force ? null : readCache(url)
      if (cached) {
        statuses[url] = cached
      } else {
        statuses[url] = 'checking'
        toCheck.push(url)
      }
    }

    await runWithLimit(toCheck, MAX_PARALLEL_CHECKS, async (url) => {
      const status = await checkUrl(url)
      statuses[url] = status
      writeCache(url, status)
    })
  }

  function statusOf(url: string): LinkStatus {
    return statuses[url] ?? 'unknown'
  }

  return { checkAll, statusOf }
}
