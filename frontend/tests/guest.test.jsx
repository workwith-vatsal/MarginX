import { expect, test, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

vi.hoisted(() => {
  vi.resetModules()
  vi.stubEnv('VITE_HOSTED', 'true')
  history.replaceState({}, '', '/demo/settings')
})

import App from '../src/App'
import { request, root } from '../src/api/client'

test('the public demo uses a separate catalog and omits management and admin tools', async () => {
  expect(root).toBe('/demo/api/v1/datasets')
  const sample = { dataset_id: 'demo-id', name: 'Sample', synthetic: true }
  const fetch = vi.fn(async (url) => {
    expect(url.startsWith(root)).toBe(true)
    return Response.json(url.includes('demo-id') ? sample : { total: 1, items: [sample] })
  })
  vi.stubGlobal('fetch', fetch)
  render(
    <MemoryRouter basename="/demo" initialEntries={['/demo/settings']}>
      <App />
    </MemoryRouter>,
  )
  expect(await screen.findByText('Read-only demo')).toBeTruthy()
  expect(screen.queryByText('Data Management')).toBeNull()
  expect(screen.queryByText('API documentation')).toBeNull()
  expect(screen.queryByText('Replace recovery codes')).toBeNull()
  expect(screen.getByText('Reports').closest('a').pathname).toBe('/demo/reports')
  expect(fetch).toHaveBeenCalledTimes(2)
})

test('the user is told how long to wait after throttling', async () => {
  vi.stubGlobal('fetch', async () => new Response('', { status: 429, headers: { 'Retry-After': '17' } }))
  await expect(request(root)).rejects.toThrow('17 seconds')
})
