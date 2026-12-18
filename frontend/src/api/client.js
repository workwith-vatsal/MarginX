import { useEffect, useState } from 'react'

export const guest = import.meta.env.VITE_HOSTED === 'true' && location.pathname.startsWith('/demo/')
export const root = (guest ? '/demo' : '') + '/api/v1/datasets'
export async function request(url, options) {
  const response = await fetch(url, options)
  if (response.status === 429) {
    throw new Error(`Busy right now. Please retry in ${response.headers.get('Retry-After') || 60} seconds.`)
  }
  if (response.status === 204) return null
  const body = await response.json().catch(() => null)
  if (!response.ok || !body) {
    const message = Array.isArray(body?.detail)
      ? body.detail.map((x) => x.error || x.msg).join(', ')
      : body?.detail
    throw new Error(message || 'Cannot reach MarginX. Check that the API and database are running.')
  }
  return body
}

export function query(path, params = {}) {
  const search = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== '' && v != null))
  return path + (search.size ? '?' + search : '')
}

export async function allPages(path, params, signal) {
  const result = []
  for (;;) {
    const body = await request(query(path, { ...params, offset: result.length, limit: 250 }), { signal })
    const page = body.data || body
    result.push(...page.items)
    if (!page.items.length || result.length >= page.total) return result
  }
}

// Snapshots are immutable. Reuse recent results within the current browser session.
const cache = new Map()
export function invalidate() {
  cache.clear()
}

export function useData(path, params = {}, all = false) {
  const key = path && (all ? 'all:' : '') + query(path, params)
  const [state, set] = useState({})
  const [attempt, retry] = useState(0)
  useEffect(() => {
    if (!key || cache.has(key)) return
    const controller = new AbortController()
    const signal = controller.signal
    set({ key })
    const pending = all ? allPages(path, params, signal) : request(key, { signal })
    pending
      .then((value) => {
        if (signal.aborted) return
        if (cache.size >= 48) cache.delete(cache.keys().next().value)
        cache.set(key, value)
        set({ key, value })
      })
      .catch((error) => {
        if (!signal.aborted) set({ key, error: error.message })
      })
    return () => controller.abort()
  }, [key, attempt])
  const value = cache.get(key) ?? (state.key === key ? state.value : undefined)
  return {
    value,
    loading: Boolean(key && !value && !(state.key === key && state.error)),
    error: state.key === key && state.error,
    retry: () => retry(attempt + 1),
  }
}
