import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import LinkCard from './LinkCard.vue'
import type { Link } from '@/types'

const LINK: Link = {
  id: '11111111-1111-4111-8111-111111111111',
  title: 'Wiki',
  url: 'https://wiki.intern.example',
  description: 'Interne Doku',
  category: 'Tools',
  logo: null,
  position: 0,
  updated_at: '2026-12-09T10:00:00Z',
}

function mountCard(overrides: Partial<Link> = {}, editable = false) {
  return mount(LinkCard, {
    props: { link: { ...LINK, ...overrides }, status: 'online', layout: 'board', editable },
  })
}

describe('LinkCard', () => {
  it('shows title, description, category and status', () => {
    const card = mountCard()

    expect(card.text()).toContain('Wiki')
    expect(card.text()).toContain('Interne Doku')
    expect(card.text()).toContain('Tools')
    expect(card.text()).toContain('Online')
  })

  it('opens the link in a new tab without leaking the opener', () => {
    const anchor = mountCard().get('a')

    expect(anchor.attributes('href')).toBe('https://wiki.intern.example')
    expect(anchor.attributes('target')).toBe('_blank')
    expect(anchor.attributes('rel')).toContain('noopener')
  })

  it('never renders a javascript: url as href', () => {
    const anchor = mountCard({ url: 'javascript:alert(1)' }).get('a')

    expect(anchor.attributes('href')).toBeUndefined()
  })

  it('shows the first letter when there is no logo', () => {
    expect(mountCard().get('.card__logo--placeholder').text()).toBe('W')
  })

  it('shows the uploaded logo with a cache-busting version', () => {
    const img = mountCard({ logo: `${LINK.id}.png` }).get('img')

    expect(img.attributes('src')).toBe(
      `/api/v1/logos/${LINK.id}.png?v=${encodeURIComponent(LINK.updated_at)}`,
    )
  })

  it('hides edit buttons for visitors', () => {
    expect(mountCard().findAll('button')).toHaveLength(0)
  })

  it('emits edit and delete for admins', async () => {
    const card = mountCard({}, true)
    const [editButton, deleteButton] = card.findAll('button')

    await editButton!.trigger('click')
    await deleteButton!.trigger('click')

    expect(card.emitted('edit')?.[0]).toEqual([LINK])
    expect(card.emitted('delete')?.[0]).toEqual([LINK])
  })
})
