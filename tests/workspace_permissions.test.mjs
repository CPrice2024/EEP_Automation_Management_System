import assert from 'node:assert/strict'
import test from 'node:test'
import { canOpenWorkspacePage as canOpen } from '../frontend/src/workspacePermissions.ts'

test('support cannot open administration, including through a direct address', () => {
  assert.equal(canOpen('ADMIN', 'administration', true), true)
  assert.equal(canOpen('IT_SUPPORT', 'administration', true), false)
})

test('shared workspace pages are available to both supported roles', () => {
  for (const role of ['ADMIN', 'IT_SUPPORT']) {
    for (const page of ['overview', 'assets', 'substations', 'towers', 'transmission-lines', 'reference-qc', 'reconciliation', 'asset-relationships', 'gis-map', 'cases', 'surveyors', 'tasks', 'response', 'reports', 'evidence', 'security']) {
      assert.equal(canOpen(role, page, true), true, `${role}: ${page}`)
    }
  }
})

test('sample dispatch and unknown roles fail closed', () => {
  assert.equal(canOpen('IT_SUPPORT', 'assignment', false), false)
  assert.equal(canOpen('IT_SUPPORT', 'assignment', true), true)
  assert.equal(canOpen('UNKNOWN', 'overview', true), false)
  assert.equal(canOpen('UNKNOWN', 'administration', true), false)
})
