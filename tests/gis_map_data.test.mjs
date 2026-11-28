import assert from 'node:assert/strict'
import test from 'node:test'
import { hasValidCoordinates } from '../frontend/src/pages/Assets/gisMapData.ts'

test('accepts finite geographic coordinates and rejects missing or invalid locations', () => {
  assert.equal(hasValidCoordinates({ latitude: 8.98, longitude: 38.75 }), true)
  assert.equal(hasValidCoordinates({ latitude: 0, longitude: 38.75 }), true)
  for (const item of [
    { latitude: null, longitude: 38.75 }, { latitude: 91, longitude: 38.75 },
    { latitude: 8.98, longitude: -181 }, { latitude: 0, longitude: 0 },
    { latitude: NaN, longitude: 38.75 }, { latitude: 8.98, longitude: Infinity },
  ]) assert.equal(hasValidCoordinates(item), false)
})
