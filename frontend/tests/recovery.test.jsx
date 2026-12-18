import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, test, vi } from 'vitest'

vi.hoisted(() => {
  vi.resetModules()
  vi.stubEnv('VITE_HOSTED', 'true')
  history.replaceState({}, '', '/settings')
})

import App from '../src/App'

const sample = {
  codes: Array.from({ length: 5 }, (_, i) => 'fixture-recovery-' + i),
  nonce: 'test-only',
  seconds: 300,
}

async function openSettings(respond) {
  const post = vi.fn(respond)
  vi.stubGlobal('fetch', async (url, options) => {
    if (url.split('?')[0] === '/api/v1/datasets') return Response.json({ items: [], total: 0 })
    return post(url, options)
  })
  render(<MemoryRouter initialEntries={['/settings']}><App /></MemoryRouter>)
  fireEvent.click(await screen.findByText('Replace recovery codes'))
  fireEvent.change(screen.getByLabelText('Administrator password'), { target: { value: 'test-only' } })
  fireEvent.change(screen.getByLabelText('Six-digit authenticator code'), { target: { value: '123456' } })
  fireEvent.click(screen.getByText('Generate five codes'))
  return post
}

test('hosted settings show the codes once and require explicit acknowledgement', async () => {
  const post = await openSettings((url) => url.endsWith('/prepare')
    ? Response.json(sample) : new Response(null, { status: 204 }))
  const codes = await screen.findByLabelText('New recovery codes')
  expect(codes.textContent).toBe(sample.codes.join('\n'))
  expect(post.mock.calls[0][0]).toBe('/auth/recovery/prepare')
  const options = post.mock.calls[0][1]
  expect(options.method).toBe('POST')
  expect(options.cache).toBe('no-store')
  expect(Object.fromEntries(options.body)).toEqual({ password: 'test-only', code: '123456' })
  expect(JSON.stringify([localStorage, sessionStorage])).not.toContain('fixture-recovery')
  const activate = screen.getByText('Activate new codes')
  expect(activate.disabled).toBe(true)
  fireEvent.click(screen.getByRole('checkbox'))
  fireEvent.click(activate)
  expect(await screen.findByRole('status')).toHaveProperty('textContent', expect.stringMatching(/are active/))
  expect(screen.queryByLabelText('New recovery codes')).toBeNull()
  expect(post.mock.calls[1][0]).toBe('/auth/recovery/confirm')
  expect(Object.fromEntries(post.mock.calls[1][1].body)).toEqual({ nonce: sample.nonce })
})

test('cancel removes the preview and sends only the cancellation request', async () => {
  const post = await openSettings(() => Response.json(sample))
  await screen.findByLabelText('New recovery codes')
  fireEvent.click(screen.getByText('Cancel'))
  expect(screen.queryByLabelText('New recovery codes')).toBeNull()
  expect(post.mock.calls[1][0]).toBe('/auth/recovery/cancel')
  expect(screen.getByText(/Replacement cancelled/)).toBeTruthy()
})

test('expired previews disappear without confirming', async () => {
  const post = await openSettings(() => Response.json({ ...sample, seconds: 0 }))
  await screen.findByText(/Preview closed/)
  expect(screen.queryByLabelText('New recovery codes')).toBeNull()
  expect(post).toHaveBeenCalledTimes(1)
})

test('leaving the page clears the preview', async () => {
  await openSettings(() => Response.json(sample))
  await screen.findByLabelText('New recovery codes')
  act(() => window.dispatchEvent(new Event('pagehide')))
  expect(screen.queryByLabelText('New recovery codes')).toBeNull()
})

test.each([[401, /session expired/], [403, /Check your password/], [429, /Too many attempts/]])(
  'preparation error %i clears credentials and never displays codes', async (status, message) => {
    await openSettings(() => new Response(null, { status }))
    expect((await screen.findByRole('alert')).textContent).toMatch(message)
    expect(screen.queryByLabelText('Administrator password')?.value || '').toBe('')
    expect(screen.queryByLabelText('Six-digit authenticator code')?.value || '').toBe('')
    expect(screen.queryByLabelText('New recovery codes')).toBeNull()
  },
)

test.each([[409, /no longer valid/], [503, /could not be confirmed/]])(
  'confirmation error %i hides the codes and avoids a false success', async (status, message) => {
    await openSettings((url) => url.endsWith('/prepare')
      ? Response.json(sample) : new Response(null, { status }))
    fireEvent.click(await screen.findByRole('checkbox'))
    fireEvent.click(screen.getByText('Activate new codes'))
    await waitFor(() => expect(screen.getByRole('alert').textContent).toMatch(message))
    expect(screen.queryByLabelText('New recovery codes')).toBeNull()
    expect(screen.queryByRole('status')).toBeNull()
  },
)
