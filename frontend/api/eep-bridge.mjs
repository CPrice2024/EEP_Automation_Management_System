const error = (status, message) => new Response(JSON.stringify({ detail: message }), {
  status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' },
})

export async function bridge(request, settings = process.env, send = fetch) {
  const secret = settings.EEP_PROXY_SECRET || ''
  if (!secret) return error(503, 'Vercel EEP_PROXY_SECRET is missing')
  if (!/^[a-f0-9]{64}$/.test(secret)) return error(503, 'Vercel EEP_PROXY_SECRET has an invalid format')
  let backend
  try { backend = new URL(settings.EEP_RENDER_URL || '') } catch { return error(503, 'Vercel EEP_RENDER_URL missing or invalid') }
  if (backend.protocol !== 'https:' ||
      !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com$/.test(backend.hostname) ||
      backend.username || backend.password || backend.port || backend.pathname !== '/' || backend.search || backend.hash) {
    return error(503, 'Vercel EEP_RENDER_URL missing or invalid')
  }
  const incoming = new URL(request.url)
  const markers = incoming.searchParams.getAll('__eep_path')
  if (markers.length !== 1) return error(400, 'Invalid API request')
  const path = markers[0]
  if (!/^(?:auth|api)\/[a-zA-Z0-9_/-]+$/.test(path) || path.includes('//') || path === 'api/eep-bridge') {
    return error(400, 'Invalid API request')
  }
  incoming.searchParams.delete('__eep_path')
  const target = new URL('/' + path, backend)
  target.search = incoming.searchParams.toString()
  if (!['GET', 'POST', 'DELETE'].includes(request.method)) return error(405, 'Method not allowed')
  const headers = new Headers({ 'x-eep-proxy-secret': secret })
  for (const name of ['content-type', 'cookie', 'origin', 'x-csrf-token']) {
    const value = request.headers.get(name)
    if (value) headers.set(name, value)
  }
  let body
  if (request.method === 'POST') {
    body = await request.arrayBuffer()
    if (body.byteLength > 65536) return error(413, 'Request too large')
  }
  try {
    const upstream = await send(target, { method: request.method, headers, body, redirect: 'manual', cache: 'no-store' })
    const out = new Headers({ 'cache-control': 'no-store' })
    const contentType = upstream.headers.get('content-type')
    if (contentType) out.set('content-type', contentType)
    for (const cookie of upstream.headers.getSetCookie()) out.append('set-cookie', cookie)
    return new Response(upstream.body, { status: upstream.status, headers: out })
  } catch {
    return error(503, 'Backend unavailable')
  }
}

// Vercel supplies a second request-context argument; do not pass it as settings.
export default { fetch(request) { return bridge(request) } }
