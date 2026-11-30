export function hasValidCoordinates<T extends { latitude: number | null; longitude: number | null }>(item: T): item is T & { latitude: number; longitude: number } {
  return typeof item.latitude === 'number' && Number.isFinite(item.latitude) && Math.abs(item.latitude) <= 90 &&
    typeof item.longitude === 'number' && Number.isFinite(item.longitude) && Math.abs(item.longitude) <= 180 &&
    !(item.latitude === 0 && item.longitude === 0)
}

/** Load a bounded set of pages without silently treating a failed page as complete. */
export async function loadAssetPages<T extends { id: string }>(
  loadPage: (offset: number, limit: number) => Promise<{ items: T[]; total: number }>,
  maximum = 5000,
): Promise<{ items: T[]; total: number }> {
  const limit = 100
  const items: T[] = []
  const seen = new Set<string>()
  let total = 0
  for (let offset = 0; offset < maximum; offset += limit) {
    const page = await loadPage(offset, Math.min(limit, maximum - offset))
    if (!Array.isArray(page.items) || !Number.isFinite(page.total) || page.total < 0) throw new Error('Invalid asset page')
    if (offset === 0) total = page.total
    for (const item of page.items) {
      if (!seen.has(item.id)) { seen.add(item.id); items.push(item) }
    }
    if (offset + page.items.length >= total) break
    if (page.items.length < Math.min(limit, maximum - offset)) throw new Error('Asset pages ended before all records were loaded')
  }
  return { items, total }
}
