export async function request<T>(path: string, options: { method?: string; body?: object; csrf?: string } = {}): Promise<T> {
  const headers: Record<string, string> = {}
  if (options.body) headers['Content-Type'] = 'application/json'
  if (options.csrf) headers['X-CSRF-Token'] = options.csrf
  const result = await fetch(path, { method: options.method || 'GET', headers, credentials: 'same-origin',
    cache: 'no-store', ...(options.body ? { body: JSON.stringify(options.body) } : {}) })
  if (!result.ok) throw new Error(`Request failed (${result.status})`)
  return result.json() as Promise<T>
}
