import { lazy, Suspense, useState } from 'react'
import { Download } from 'lucide-react'
import { useData } from '../api/client'
import { exportCSV, format } from '../format'
import { financial, Pager, Status, Table, Tabs, useWorkspace } from '../components/UI'
const Trend = lazy(() => import('./Overview').then((module) => ({ default: module.Trend })))

const options = {
  sales: {
    month: 'Monthly',
    quarter: 'Quarterly',
    promotion: 'Discounts',
    method: 'Payment methods',
    status: 'Order status',
    reason: 'Returns',
  },
  products: { product: 'Products', category: 'Categories' },
  regions: { state: 'States', city: 'Cities' },
}
const names = {
  month: 'period',
  quarter: 'period',
  product: 'product',
  category: 'category',
  state: 'state',
  city: 'city',
  promotion: 'promotion',
  method: 'method',
  status: 'status',
  reason: 'reason',
}
const operational = [
  ['discounts', 'Discounts'],
  ['discount_dependency', 'Discount dependency', 'percent'],
  ['freight', 'Shipping'],
  ['delivery_failure_rate', 'Delivery failures', 'percent'],
  ['cod_failure_rate', 'COD failures', 'percent'],
  ['failed_cod_cost', 'Failed COD costs'],
  ['refunds', 'Refunds'],
]

function DownloadRows({ rows, name }) {
  const { dataset } = useWorkspace()
  return (
    <button
      onClick={() => exportCSV((dataset.synthetic ? 'Synthetic-' : '') + name, rows)}
      disabled={!rows.length}
    >
      <Download />
      CSV
    </button>
  )
}

export function Analysis({ page }) {
  const { base, filters } = useWorkspace()
  const [key, set] = useState(Object.keys(options[page])[0])
  const time = key === 'month' || key === 'quarter'
  const path = page === 'sales' && !time ? 'breakdown/' + key : page
  const params = page === 'sales' ? (time ? { interval: key } : {}) : { level: key }
  const task = useData(base + '/' + path, { ...filters, ...params }, true)
  const cols = [
    [names[key], time ? 'Period' : key, 'text'],
    ...financial,
    ...(time
      ? [
          ['sales_growth', 'Sales growth', 'percent'],
          ['contribution_change', 'Profit change'],
        ]
      : []),
    ...operational,
    ['gross', 'Gross sales'],
    ['cogs', 'COGS'],
    ['aov', 'Order value'],
    ['fulfilment', 'Fulfilment'],
    ['fees', 'Fees'],
  ]
  return (
    <div className="stack">
      <Tabs values={options[page]} active={key} change={set} />
      <Status task={task}>
        {(rows) => (
          <>
            {time && (
              <Suspense fallback={<div className="waiting">Loading chart…</div>}>
                <Trend rows={rows} />
              </Suspense>
            )}
            {rows.some((r) => r.high_sales_low_margin) && (
              <div className="notice">
                High sales with below-average margin ·{' '}
                {rows
                  .filter((r) => r.high_sales_low_margin)
                  .map((r) => r[key])
                  .join(', ')}
              </div>
            )}
            <section className="panel">
              <div className="row pad">
                <h2>{options[page][key]} performance</h2>
                <DownloadRows name={key} rows={rows} />
              </div>
              <Table key={key} rows={rows} columns={cols} />
            </section>
            <p>
              Scroll across for operational costs and rates. Orders can appear in multiple groups. Rates
              use distinct eligible orders.
            </p>
          </>
        )}
      </Status>
    </div>
  )
}

function CustomerList({ windows }) {
  const { base, filters, precision } = useWorkspace()
  const [offset, jump] = useState(0)
  const task = useData(base + '/customers', { ...filters, offset, limit: 15, lifetime_windows: windows })
  return (
    <Status task={task}>
      {({ data }) => (
        <>
          <section className="panel">
            <div className="detailsgrid">
              {[
                ['buyers', 'Buyers', 'count'],
                ['new_buyers', 'New buyers', 'count'],
                ['repeat_buyers', 'Repeat buyers', 'count'],
                ['repeat_rate', 'Repeat purchase rate', 'percent'],
                ['average_spend', 'Average spend'],
                ['frequency', 'Orders per buyer', 'number'],
                ['estimated_contribution_ltv', 'Estimated contribution LTV'],
              ].map(([k, label, type]) => (
                <div key={k}>
                  <span>{label}</span>
                  <strong data-kpi={k}>{format(data[k], type, precision)}</strong>
                </div>
              ))}
            </div>
          </section>
          <p>
            LTV assumes buyer contribution repeats for {windows} identical observation{' '}
            {windows === 1 ? 'window' : 'windows'}. This estimate excludes non-buyers and has no
            predictive validation.
          </p>
          <section className="panel">
            <h2 className="pad">Customer profitability</h2>
            <Table
              sortable={false}
              rows={data.customers.items}
              size={15}
              columns={[
                ['customer_id', 'Customer ID', 'text'],
                ['segment', 'Segment', 'text'],
                ['purchases', 'Purchases', 'count'],
                ...financial.slice(0, 2),
              ]}
            />
            <Pager {...data.customers} go={jump} />
          </section>
        </>
      )}
    </Status>
  )
}

function Segments({ tab }) {
  const { base, filters } = useWorkspace()
  const cohorts = tab === 'cohorts'
  const task = useData(base + (cohorts ? '/cohorts' : '/breakdown/' + tab), filters, true)
  return (
    <Status task={task}>
      {(rows) => (
        <section className="panel">
          <div className="row pad">
            <h2>{cohorts ? 'Retention by acquisition month' : 'Purchase behaviour'}</h2>
            <DownloadRows rows={rows} name={tab} />
          </div>
          <Table
            rows={rows}
            columns={
              cohorts
                ? [
                    ['cohort', 'Cohort', 'text'],
                    ['age', 'Months since first purchase', 'count'],
                    ['size', 'Buyers', 'count'],
                    ['active', 'Active', 'count'],
                    ['retention', 'Retention', 'percent'],
                  ]
                : [[tab, tab.replace('_', ' '), 'text'], ...financial]
            }
          />
        </section>
      )}
    </Status>
  )
}

export function Customers() {
  const [tab, select] = useState('customers')
  const [windows, set] = useState(1)
  return (
    <div className="stack">
      <div className="row wrap">
        <Tabs
          values={{
            customers: 'Customers',
            segment: 'Segments',
            buyer_type: 'New vs returning',
            cohorts: 'Cohorts',
          }}
          active={tab}
          change={select}
        />
        {tab === 'customers' && (
          <label>
            LTV horizon
            <select value={windows} onChange={(e) => set(Number(e.target.value))}>
              {[1, 2, 3, 4].map((n) => (
                <option key={n} value={n}>
                  {n} observation {n === 1 ? 'window' : 'windows'}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      {tab === 'customers' ? <CustomerList windows={windows} /> : <Segments key={tab} tab={tab} />}
    </div>
  )
}
