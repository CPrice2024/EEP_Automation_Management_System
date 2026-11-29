import { test } from 'node:test'
import assert from 'node:assert/strict'
import handler, { bridge } from '../api/eep-bridge.mjs'

const settings = { EEP_PROXY_SECRET: 'a'.repeat(64), EEP_RENDER_URL: 'https://example.onrender.com' }

test('forwards login securely and returns the session cookie', async () => {
  const request = new Request('https://example.vercel.app/api/eep-bridge?__eep_path=auth/local/login', {
    method: 'POST', headers: { 'content-type': 'application/json', origin: 'https://example.vercel.app', 'x-eep-proxy-secret': 'forged' },
    body: JSON.stringify({ username: 'sample', password: 'sample' }),
  })
  const response = await bridge(request, settings, async (target, init) => {
    assert.equal(target.href, 'https://example.onrender.com/auth/local/login')
    assert.equal(init.headers.get('x-eep-proxy-secret'), settings.EEP_PROXY_SECRET)
    assert.equal(init.headers.get('origin'), 'https://example.vercel.app')
    assert.equal(init.redirect, 'manual')
    assert.deepEqual(JSON.parse(Buffer.from(init.body).toString()), { username: 'sample', password: 'sample' })
    return new Response('{"status":"signed_in"}', { headers: { 'set-cookie': '__Host-eep_session=test; Secure; HttpOnly; Path=/' } })
  })
  assert.equal(response.status, 200)
  assert.match(response.headers.get('set-cookie'), /HttpOnly/)
  assert.equal(response.headers.get('cache-control'), 'no-store')
})

test('preserves API filters and rejects unsafe destinations and paths', async () => {
  const request = new Request('https://example.vercel.app/api/eep-bridge?__eep_path=api/secure-dispatch/assets&limit=20')
  const response = await bridge(request, settings, async target => {
    assert.equal(target.href, 'https://example.onrender.com/api/secure-dispatch/assets?limit=20')
    return new Response('{}')
  })
  assert.equal(response.status, 200)
  assert.equal((await bridge(request, { ...settings, EEP_RENDER_URL: 'https://evil.example' })).status, 503)
  assert.equal((await bridge(new Request('https://example.vercel.app/api/eep-bridge?__eep_path=api/../secret'), settings)).status, 400)
  assert.equal((await bridge(new Request('https://example.vercel.app/api/eep-bridge?__eep_path=api/a&__eep_path=api/b'), settings)).status, 400)
})

test('identifies configuration issues without exposing values', async () => {
  const request = new Request('https://example.vercel.app/api/eep-bridge?__eep_path=auth/local/session')
  const missingSecret = await bridge(request, { EEP_RENDER_URL: 'https://example.onrender.com' })
  assert.equal((await missingSecret.json()).detail, 'Vercel EEP_PROXY_SECRET is missing')
  const malformedSecret = await bridge(request, { ...settings, EEP_PROXY_SECRET: 'not-a-secret' })
  assert.equal((await malformedSecret.json()).detail, 'Vercel EEP_PROXY_SECRET has an invalid format')
  const invalidUrl = await bridge(request, { ...settings, EEP_RENDER_URL: 'https://user:password@example.onrender.com' })
  const result = await invalidUrl.text()
  assert.match(result, /EEP_RENDER_URL/)
  assert.doesNotMatch(result, /password/)
})

test('Vercel request context is not mistaken for environment settings', async () => {
  const oldSecret = process.env.EEP_PROXY_SECRET
  const oldUrl = process.env.EEP_RENDER_URL
  const oldFetch = globalThis.fetch
  process.env.EEP_PROXY_SECRET = settings.EEP_PROXY_SECRET
  process.env.EEP_RENDER_URL = settings.EEP_RENDER_URL
  globalThis.fetch = async () => new Response('{}', { status: 401 })
  try {
    const request = new Request('https://example.vercel.app/api/eep-bridge?__eep_path=auth/local/session')
    assert.equal((await handler.fetch(request, { waitUntil() {} })).status, 401)
  } finally {
    if (oldSecret === undefined) delete process.env.EEP_PROXY_SECRET
    else process.env.EEP_PROXY_SECRET = oldSecret
    if (oldUrl === undefined) delete process.env.EEP_RENDER_URL
    else process.env.EEP_RENDER_URL = oldUrl
    globalThis.fetch = oldFetch
  }
})
