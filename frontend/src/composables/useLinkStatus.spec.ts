import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  CACHE_TTL_MS,
  checkUrl,
  readCache,
  runWithLimit,
  useLinkStatus,
  writeCache,
} from './useLinkStatus'

beforeEach(() => {
  sessionStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('checkUrl', () => {
  it('is online when the server answers', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null)))

    expect(await checkUrl('https://wiki.intern.example')).toBe('online')
  })

  it('sends a no-cors HEAD request without cookies', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null))
    vi.stubGlobal('fetch', fetchMock)

    await checkUrl('https://wiki.intern.example')

    expect(fetchMock).toHaveBeenCalledWith(
      'https://wiki.intern.example',
      expect.objectContaining({ method: 'HEAD', mode: 'no-cors', credentials: 'omit' }),
    )
  })

  it('is offline on a network error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    expect(await checkUrl('https://down.intern.example')).toBe('offline')
  })

  it('is offline after the timeout', async () => {
    vi.useFakeTimers()
    vi.stubGlobal(
      'fetch',
      vi.fn(
        (_url: string, init: RequestInit) =>
          new Promise((_resolve, reject) => {
            init.signal?.addEventListener('abort', () => reject(new DOMException('', 'AbortError')))
          }),
      ),
    )

    const result = checkUrl('https://slow.intern.example', 1000)
    await vi.advanceTimersByTimeAsync(1000)

    expect(await result).toBe('offline')
  })
})

describe('status cache', () => {
  it('returns a fresh entry', () => {
    writeCache('https://a.example', 'online', 1_000)

    expect(readCache('https://a.example', 1_000 + CACHE_TTL_MS - 1)).toBe('online')
  })

  it('ignores an expired entry', () => {
    writeCache('https://a.example', 'online', 1_000)

    expect(readCache('https://a.example', 1_000 + CACHE_TTL_MS)).toBeNull()
  })

  it('ignores garbage', () => {
    sessionStorage.setItem('linkStatus:https://a.example', '{oops')

    expect(readCache('https://a.example')).toBeNull()
  })
})

describe('runWithLimit', () => {
  it('never runs more tasks than the limit at once', async () => {
    let running = 0
    let maxRunning = 0

    await runWithLimit([1, 2, 3, 4, 5, 6, 7], 3, async () => {
      running++
      maxRunning = Math.max(maxRunning, running)
      await new Promise((resolve) => setTimeout(resolve, 5))
      running--
    })

    expect(maxRunning).toBe(3)
  })

  it('processes every item', async () => {
    const seen: number[] = []

    await runWithLimit([1, 2, 3], 2, async (item) => {
      seen.push(item)
    })

    expect(seen.sort()).toEqual([1, 2, 3])
  })
})

describe('useLinkStatus', () => {
  it('checks each url once and caches the result', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null))
    vi.stubGlobal('fetch', fetchMock)
    const { checkAll, statusOf } = useLinkStatus()

    await checkAll(['https://cached.example', 'https://cached.example'])
    await checkAll(['https://cached.example'])

    expect(statusOf('https://cached.example')).toBe('online')
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('rechecks when forced', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null))
    vi.stubGlobal('fetch', fetchMock)
    const { checkAll } = useLinkStatus()

    await checkAll(['https://forced.example'])
    await checkAll(['https://forced.example'], { force: true })

    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})
