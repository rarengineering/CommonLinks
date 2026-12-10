import { defineStore } from 'pinia'
import { ref } from 'vue'
import * as linksApi from '@/api/links'
import { ApiError } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import type { Link, LinkInput } from '@/types'

export const useLinksStore = defineStore('links', () => {
  const links = ref<Link[]>([])
  const loading = ref(false)
  const loadError = ref<string | null>(null)

  async function load(): Promise<void> {
    loading.value = true
    loadError.value = null
    try {
      links.value = await linksApi.fetchLinks()
    } catch (error) {
      loadError.value =
        error instanceof Error ? error.message : 'Links konnten nicht geladen werden'
    } finally {
      loading.value = false
    }
  }

  /**
   * Create or update a link, then upload or remove its logo if requested.
   * If only the logo step fails, a LogoSaveError carries the saved link, so the
   * form can switch to editing it instead of creating a duplicate on retry.
   */
  async function save(
    existing: Link | null,
    input: LinkInput,
    logo: { file: File | null; remove: boolean },
  ): Promise<Link> {
    return handleAuthErrors(async () => {
      let link = existing
        ? await linksApi.updateLink(existing.id, input, existing.position)
        : await linksApi.createLink(input)
      replaceOrAppend(link)

      try {
        if (logo.file) {
          link = await linksApi.uploadLogo(link.id, logo.file)
        } else if (logo.remove && link.logo) {
          link = await linksApi.deleteLogo(link.id)
        }
      } catch (error) {
        const reason = error instanceof Error ? error.message : 'unbekannter Fehler'
        throw new LogoSaveError(link, `Link gespeichert, aber Logo fehlgeschlagen: ${reason}`)
      }
      replaceOrAppend(link)
      return link
    })
  }

  async function remove(link: Link): Promise<void> {
    await handleAuthErrors(async () => {
      await linksApi.deleteLink(link.id)
      links.value = links.value.filter((item) => item.id !== link.id)
    })
  }

  function replaceOrAppend(link: Link): void {
    const index = links.value.findIndex((item) => item.id === link.id)
    if (index === -1) links.value.push(link)
    else links.value[index] = link
  }

  /** On 401 the session has expired: reset the auth state, then rethrow for the UI. */
  async function handleAuthErrors<T>(action: () => Promise<T>): Promise<T> {
    try {
      return await action()
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        useAuthStore().sessionExpired()
      }
      throw error
    }
  }

  return { links, loading, loadError, load, save, remove }
})

export class LogoSaveError extends Error {
  constructor(
    public readonly link: Link,
    message: string,
  ) {
    super(message)
    this.name = 'LogoSaveError'
  }
}
