/** A link as returned by the API (see models/link.py). */
export interface Link {
  id: string
  title: string
  url: string
  description: string | null
  category: string | null
  logo: string | null
  position: number
  updated_at: string
}

/** Fields an admin can edit. */
export interface LinkInput {
  title: string
  url: string
  description: string | null
  category: string | null
}

export interface User {
  username: string
}

export type LinkStatus = 'checking' | 'online' | 'offline' | 'unknown'

export type Layout = 'board' | 'list'
