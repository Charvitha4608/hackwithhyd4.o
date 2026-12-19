/**
 * Preload the family photos at start-up.
 *
 * Why: `PersonPhoto` renders `<img src="/photos/<id>.svg">`, so each file is only fetched when
 * its screen first opens. On the payee and favourites grids that showed as empty circles for
 * about a second, which on stage reads as a broken screen. Decoding them once up front costs a
 * few KB and removes the flash. Browser-only and failure-tolerant: a missing file is ignored,
 * because a photo is never required for the guidance to work.
 */
import { CONTACT_IDS } from './catalogue'

/** Everyone with a photo in `frontend/public/photos/`: the contacts plus the elders. */
export const PHOTO_IDS: readonly string[] = [...CONTACT_IDS, 'amma', 'nanna']

export function photoUrl(id: string): string {
  return `/photos/${id}.svg`
}

/** Fire-and-forget: warms the browser cache. Safe to call more than once. */
export function preloadPhotos(ids: readonly string[] = PHOTO_IDS): void {
  if (typeof window === 'undefined' || typeof Image === 'undefined') return
  for (const id of ids) {
    const img = new Image()
    img.decoding = 'async'
    img.src = photoUrl(id)
  }
}
