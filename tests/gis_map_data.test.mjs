import assert from 'node:assert/strict'
import test from 'node:test'
import { hasValidCoordinates, loadAssetPages } from '../frontend/src/pages/Assets/gisMapData.ts'

test('accepts finite geographic coordinates and rejects missing or invalid locations', () => {
  assert.equal(hasValidCoordinates({ latitude: 8.98, longitude: 38.75 }), true)
  assert.equal(hasValidCoordinates({ latitude: 0, longitude: 38.75 }), true)
  for (const item of [
    { latitude: null, longitude: 38.75 }, { latitude: 91, longitude: 38.75 },
    { latitude: 8.98, longitude: -181 }, { latitude: 0, longitude: 0 },
    { latitude: NaN, longitude: 38.75 }, { latitude: 8.98, longitude: Infinity },
  ]) assert.equal(hasValidCoordinates(item), false)
})

test('loads all asset pages and removes duplicate IDs', async () => {
  const calls = []
  const result = await loadAssetPages(async (offset, limit) => {
    calls.push([offset, limit])
    return { total: 101, items: offset === 0 ? Array.from({length: 100}, (_, i) => ({id: String(i)})) : [{id: '100'}] }
  })
  assert.equal(result.items.length, 101)
  assert.deepEqual(calls, [[0, 100], [100, 100]])
  const duplicate = await loadAssetPages(async offset => ({ total: 101, items: offset === 0 ? Array.from({length: 100}, (_, i) => ({id: String(i)})) : [{id: '0'}] }))
  assert.equal(duplicate.items.length, 100)
})

test('does not hide a failed or prematurely empty page', async () => {
  await assert.rejects(loadAssetPages(async () => ({total: 150, items: []})), /ended/)
  await assert.rejects(loadAssetPages(async offset => {
    if (offset) throw new Error('network error')
    return {total: 101, items: Array.from({length: 100}, (_, i) => ({id: String(i)}))}
  }), /network error/)
})
