export function hasValidCoordinates<T extends { latitude: number | null; longitude: number | null }>(item: T): item is T & { latitude: number; longitude: number } {
  return typeof item.latitude === 'number' && Number.isFinite(item.latitude) && Math.abs(item.latitude) <= 90 &&
    typeof item.longitude === 'number' && Number.isFinite(item.longitude) && Math.abs(item.longitude) <= 180 &&
    !(item.latitude === 0 && item.longitude === 0)
}
