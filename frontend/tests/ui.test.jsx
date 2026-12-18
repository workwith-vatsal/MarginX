import { expect, test, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../src/App'
import { query, allPages } from '../src/api/client'
import { format, istDate } from '../src/format'

const dataset = {
  dataset_id: 'a',
  name: 'Fixture',
  synthetic: true,
  first_order: '2025-01-01',
  last_order: '2025-12-31',
  counts: { orders: 2 },
}
function mount(path, router) {
  const fetch = vi.fn(async (url, opts) => {
    const key = url.split('/datasets').at(-1).split('?')[0]
    const body =
      key === '' && !opts.method
        ? { total: 1, items: [dataset] }
        : key === '/a' && !opts.method
          ? dataset
          : router(url, opts)
    return Response.json(body)
  })
  vi.stubGlobal('fetch', fetch)
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
  return fetch
}

test('local settings have no hosted recovery controls', async () => {
  mount('/settings', () => ({}))
  await screen.findByText('Display preferences')
  expect(screen.queryByText('Replace recovery codes')).toBeNull()
})

test('reports block downloads on empty selections', async () => {
  mount('/reports', () => ({ data: { baseline: { orders: 0 } } }))
  expect(await screen.findByText(/No orders match/)).toBeTruthy()
  expect(screen.queryByText('Management review')).toBeNull()
})

test('scenario validation restricts unsupported rates and protects against duplicate plan names', async () => {
  mount('/simulator', () => ({
    data: { inputs: { shipping: '90' }, enabled: { shipping: true }, baseline: { orders: 2 } },
  }))
  await screen.findByText('Run scenario')
  expect(screen.getByLabelText('Return rate').disabled).toBe(true)
  fireEvent.change(screen.getByLabelText('Shipping per dispatch'), { target: { value: '-1' } })
  expect(screen.getByText('Run scenario').disabled).toBe(true)
  fireEvent.click(screen.getByText('Reset'))
  fireEvent.click(screen.getByText('Add scenario'))
  fireEvent.change(screen.getByLabelText('Scenario name'), { target: { value: 'Plan 1' } })
  fireEvent.click(screen.getByText('Compare scenarios'))
  expect(await screen.findByRole('alert')).toBeTruthy()
  fireEvent.click(screen.getByText('Remove selected plan'))
  expect(screen.getByText('Run scenario').disabled).toBe(false)
})
test('new plan names avoid existing names regardless of case or spaces', async () => {
  mount('/simulator', () => ({
    data: { inputs: { shipping: '90' }, enabled: { shipping: true }, baseline: { orders: 2 } },
  }))
  await screen.findByText('Run scenario')
  fireEvent.change(screen.getByLabelText('Scenario name'), { target: { value: ' plan 2 ' } })
  fireEvent.click(screen.getByText('Add scenario'))
  expect(screen.getByLabelText('Scenario name').value).toBe('Plan 3')
})
test('INR grouping, zero sales, precision, and IST midnight', () => {
  expect(format('19874152.00')).toBe('₹1,98,74,152.00')
  expect(format(0, 'money')).toBe('₹0.00')
  expect(format(null, 'percent')).toBe('—')
  expect(format('25.07177', 'percent')).toBe('25.07%')
  expect(istDate('2025-01-01T19:00:00Z')).toBe('2025-01-02')
})
test('filters encode values and omit blanks', () => {
  expect(query('/x', { city: 'New Delhi', status: '', category: 'A&B' })).toBe(
    '/x?city=New+Delhi&category=A%26B',
  )
})
test('reads all pages without dropping the final partial page', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url) => Response.json({ total: 3, items: url.includes('offset=0') ? [1, 2] : [3] })),
  )
  expect(await allPages('/test', {})).toEqual([1, 2, 3])
})
test('empty results are distinct from failures', async () => {
  mount('/regions', () => ({ data: { total: 0, items: [] } }))
  expect(await screen.findByText('No matching records.')).toBeTruthy()
})
test('recover from a failed connection', async () => {
  vi.stubGlobal(
    'fetch',
    vi
      .fn()
      .mockRejectedValueOnce(new Error('Offline'))
      .mockResolvedValue(Response.json({ total: 0, items: [] })),
  )
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  )
  fireEvent.click(await screen.findByText('Reconnect'))
  expect(await screen.findByText('Add your first dataset')).toBeTruthy()
})
test('settings persist locally', async () => {
  mount('/settings', () => ({}))
  fireEvent.change(await screen.findByLabelText(/Currency display/), { target: { value: '0' } })
  expect(localStorage.getItem('mx-digits')).toBe('0')
})
test('sort and paginate products, then switch to categories', async () => {
  const data = Array.from({ length: 11 }, (_, i) => ({
    product: 'SKU ' + i,
    net: i,
    category: 'Category ' + i,
  }))
  mount('/products', () => ({ data: { total: 11, items: data } }))
  fireEvent.click(await screen.findByRole('button', { name: 'Net sales' }))
  expect(screen.getByText('SKU 10')).toBeTruthy()
  fireEvent.click(screen.getByLabelText('Next page'))
  expect(screen.getByText('SKU 0')).toBeTruthy()
  fireEvent.click(screen.getByText('Categories'))
  expect(await screen.findByText('Category 0')).toBeTruthy()
})
test('preview surfaces missing records and requires revalidation after mapping', async () => {
  const fetch = mount('/data', (url) =>
    url.endsWith('/preview')
      ? {
          valid: false,
          errors: [{ error: 'Invalid column' }],
          tables: {
            orders: {
              count: 1,
              missing: { Sale: 1 },
              columns: ['Sale'],
              expected: ['order_id'],
              sample: [],
            },
          },
        }
      : { total: 0, items: [] },
  )
  fireEvent.click(await screen.findByText('Import dataset'))
  fireEvent.change(screen.getByLabelText('Dataset files'), {
    target: { files: [new File(['Sale'], 'orders.csv')] },
  })
  fireEvent.click(screen.getByText('Preview & validate'))
  expect(await screen.findByText('Invalid column')).toBeTruthy()
  fireEvent.change(screen.getByLabelText(/Sale/), { target: { value: 'order_id' } })
  fireEvent.click(screen.getByText('Preview & validate'))
  await waitFor(() =>
    expect(fetch.mock.calls.at(-1)[1].body.get('mapping')).toBe('{"orders":{"Sale":"order_id"}}'),
  )
})
test('cancel deletion never sends DELETE', async () => {
  const fetch = mount('/data', () => ({ items: [], total: 0 }))
  fireEvent.click(await screen.findByText('Delete'))
  fireEvent.click(screen.getByText('Cancel'))
  expect(fetch.mock.calls.some(([, opts]) => opts.method === 'DELETE')).toBe(false)
})
