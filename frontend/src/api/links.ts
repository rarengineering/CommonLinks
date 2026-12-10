import type { Link, LinkInput } from '@/types'
import { apiFetch } from './client'

export function fetchLinks(): Promise<Link[]> {
  return apiFetch<Link[]>('/links')
}

export function createLink(input: LinkInput): Promise<Link> {
  return apiFetch<Link>('/links', { method: 'POST', body: JSON.stringify(input) })
}

export function updateLink(id: string, input: LinkInput, position: number): Promise<Link> {
  return apiFetch<Link>(`/links/${encodeURIComponent(id)}`, {
    method: 'PUT',
    body: JSON.stringify({ ...input, position }),
  })
}

export function deleteLink(id: string): Promise<void> {
  return apiFetch<void>(`/links/${encodeURIComponent(id)}`, { method: 'DELETE' })
}

export function uploadLogo(id: string, file: File): Promise<Link> {
  const form = new FormData()
  form.append('file', file)
  return apiFetch<Link>(`/links/${encodeURIComponent(id)}/logo`, { method: 'POST', body: form })
}

export function deleteLogo(id: string): Promise<Link> {
  return apiFetch<Link>(`/links/${encodeURIComponent(id)}/logo`, { method: 'DELETE' })
}

/** URL of a link's logo. `updated_at` changes on every upload, which busts the browser cache. */
export function logoUrl(link: Link): string | null {
  if (!link.logo) return null
  return `/api/v1/logos/${encodeURIComponent(link.logo)}?v=${encodeURIComponent(link.updated_at)}`
}
