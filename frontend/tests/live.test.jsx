import { test, expect, vi } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../src/App'

const api = 'http://127.0.0.1:8000'
const fetchLive = globalThis.fetch
const timeout = { timeout: 40000 }
const currency = [
  'net',
  'contribution',
  'gross',
  'discounts',
  'refunds',
  'cogs',
  'gross_profit',
  'freight',
  'fulfilment',
  'fees',
  'aov',
  'failed_cod_cost',
]
const rates = ['margin', 'return_rate', 'cod_failure_rate', 'repeat_rate']
function compare(container, fields, expected) {
  for (const k of fields) {
    const element = container.querySelector('[data-kpi="' + k + '"]')
    expect(element, k).toBeTruthy()
    const text = element.textContent
    if (expected[k] == null) {
      expect(text).toBe('—')
      continue
    }
    expect(Number(text.replace(/[₹,%]/g, '')), k).toBe(Number(Number(expected[k]).toFixed(2)))
    if (rates.includes(k)) expect(text.endsWith('%')).toBe(true)
    if (currency.includes(k)) expect(text.startsWith('₹')).toBe(true)
  }
}

test('rendered dashboard, SKU selection and customer KPIs reconcile with independent HTTP requests', async () => {
  const catalog = await (await fetchLive(api + '/api/v1/datasets?limit=250')).json()
  const sample = catalog.items.find(
    (d) => d.digest === 'dfe8528372be36359da67d11d502426519f28a8383580e698e1c256abee2b014',
  )
  expect(sample, 'Load the Milestone 1 snapshot first').toBeTruthy()
  const path = api + '/api/v1/datasets/' + sample.dataset_id
  const get = async (url) => {
    const r = await fetchLive(path + url)
    expect(r.status).toBe(200)
    return (await r.json()).data
  }
  const totals = await get('/overview')
  const product = await get('/overview?product_id=1')
  const buyers = await get('/customers?limit=1')
  localStorage.setItem('mx-dataset', sample.dataset_id)
  vi.stubGlobal('fetch', (url, options) => fetchLive(api + url, options))
  const { container } = render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  )
  await screen.findByText('₹1,98,74,152.00', {}, timeout)
  const fields = [...currency, 'margin', 'orders', 'return_rate', 'cod_failure_rate']
  compare(container, fields, totals)
  await screen.findByText('Canvas backpack', {}, timeout)
  fireEvent.click(screen.getByRole('button', { name: 'Filters' }))
  await screen.findByRole('option', { name: 'Pulse earbuds' }, { ...timeout })
  fireEvent.change(screen.getByRole('combobox', { name: 'Product' }), { target: { value: '1' } })
  fireEvent.click(screen.getByRole('button', { name: 'Apply filters' }))
  await waitFor(
    () => expect(container.querySelector('[data-kpi=margin]')?.textContent).toBe('3.95%'),
    timeout,
  )
  compare(container, fields, product)
  fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
  fireEvent.click(screen.getByRole('link', { name: 'Customer Intelligence' }))
  await screen.findAllByText('5,840', {}, timeout)
  compare(
    container,
    [
      'buyers',
      'new_buyers',
      'repeat_buyers',
      'repeat_rate',
      'average_spend',
      'frequency',
      'estimated_contribution_ltv',
    ],
    buyers,
  )
}, 120000)

test('decision screens reconcile observed expenses and two plans with the live sample', async () => {
  const catalog = await (await fetchLive(api + '/api/v1/datasets?limit=250')).json()
  const sample = catalog.items.find(
    (d) => d.digest === 'dfe8528372be36359da67d11d502426519f28a8383580e698e1c256abee2b014',
  )
  localStorage.setItem('mx-dataset', sample.dataset_id)
  vi.stubGlobal('fetch', (url, options) => fetchLive(api + url, options))
  const { container } = render(
    <MemoryRouter initialEntries={['/leakage']}>
      <App />
    </MemoryRouter>,
  )
  await screen.findByText('₹5,19,258.87', {}, timeout)
  expect(screen.getByText('₹1,49,408.00')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Opportunities' }))
  expect(screen.getByText('₹3,84,936.75')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Margin gaps' }))
  expect(screen.getByText('₹4,93,778.72', { selector: 'summary b' })).toBeTruthy()
  fireEvent.click(screen.getByText('Test a scenario'))
  await screen.findByText('Add scenario', {}, timeout)
  fireEvent.click(screen.getByText('Add scenario'))
  fireEvent.change(screen.getByLabelText('Shipping per dispatch'), { target: { value: '80' } })
  fireEvent.click(screen.getByText('Compare scenarios'))
  await screen.findByText('₹1,67,048.00', {}, timeout)
  const read = (key) =>
    Array.from(container.querySelectorAll('[data-estimate=' + key + ']'), (cell) => cell.textContent)
  expect(read('contribution')).toEqual(['₹49,82,802.66', '₹51,49,850.66'])
  expect(read('change_pct')).toEqual(['0.00%', '3.35%'])
  fireEvent.click(screen.getByText('Reset'))
  expect(read('delta')).toEqual([])
}, 120000)

test('reports preview reconciles with the overview and downloads the scoped PDF', async () => {
  const catalog = await (await fetchLive(api + '/api/v1/datasets?limit=250')).json()
  const sample = catalog.items.find((d) => d.digest.startsWith('dfe8528372be'))
  localStorage.setItem('mx-dataset', sample.dataset_id)
  const overview = await (
    await fetchLive(api + '/api/v1/datasets/' + sample.dataset_id + '/overview')
  ).json()
  vi.stubGlobal('fetch', (url, options) => fetchLive(api + url, options))
  const link = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  const create = vi.fn(() => 'blob:test')
  URL.createObjectURL = create
  URL.revokeObjectURL = vi.fn()
  try {
    const { container } = render(
      <MemoryRouter initialEntries={['/reports']}>
        <App />
      </MemoryRouter>,
    )
    const button = await screen.findByRole('button', { name: /Management review/ }, timeout)
    compare(container, ['net', 'gross_profit', 'contribution', 'margin'], overview.data)
    expect(screen.getByText('Power BI package')).toBeTruthy()
    fireEvent.click(button)
    await waitFor(() => expect(link).toHaveBeenCalledOnce(), timeout)
    expect(create.mock.calls[0][0].type).toBe('application/pdf')
    expect(link.mock.instances[0].download).toMatch(/Synthetic-Management-.*\.pdf$/)
  } finally {
    link.mockRestore()
  }
}, 120000)
