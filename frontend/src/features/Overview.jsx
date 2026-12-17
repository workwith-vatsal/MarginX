import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, ChevronDown, IndianRupee, Percent, ShoppingBag, Wallet, Info } from 'lucide-react'
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
} from 'recharts'
import { compact, format } from '../format'
import { useData } from '../api/client'
import { Status, useWorkspace, Table, financial } from '../components/UI'

const colors = ['#6954eb', '#0baf92', '#4185ed', '#e99a32']
const metrics = [
  ['net', 'Net sales', 'money', IndianRupee, 'Gross sales less discounts and recognised refunds'],
  [
    'contribution',
    'Contribution profit',
    'money',
    Wallet,
    'Gross profit less shipping, fulfilment and payment fees',
  ],
  ['margin', 'Contribution margin', 'percent', Percent, 'Contribution profit divided by net sales'],
  [
    'orders',
    'Total orders',
    'count',
    ShoppingBag,
    'Distinct orders including failures and cancellations',
  ],
]
const extras = [
  ['gross', 'Gross sales'],
  ['discounts', 'Discounts'],
  ['refunds', 'Refunds'],
  ['cogs', 'Cost of goods sold'],
  ['gross_profit', 'Gross profit'],
  ['aov', 'Average order value'],
  ['freight', 'Shipping'],
  ['fulfilment', 'Fulfilment'],
  ['fees', 'Payment fees'],
  ['return_rate', 'Return rate', 'percent'],
  ['cod_failure_rate', 'COD failure rate', 'percent'],
  ['failed_cod_cost', 'Failed COD costs'],
]
function changes(rows, key, type) {
  const prev = rows.at(-2),
    last = rows.at(-1)
  if (!prev || prev[key] == null || last[key] == null || (!Number(prev[key]) && type !== 'percent'))
    return null
  const months = (p) => Number(p.slice(0, 4)) * 12 + Number(p.slice(5))
  if (months(last.period) - months(prev.period) !== 1) return null
  const delta = Number(last[key]) - Number(prev[key])
  if (type !== 'percent' && Number(prev[key]) < 0)
    return {
      rate: delta,
      label: (delta > 0 ? '+' : '') + compact(delta),
      period: 'Absolute change from negative base',
    }
  const rate = type === 'percent' ? delta : (delta / Number(prev[key])) * 100
  return {
    rate,
    label: (rate > 0 ? '+' : '') + rate.toFixed(1) + (type === 'percent' ? ' pp' : '%'),
    period: last.period + ' vs ' + prev.period,
  }
}
function Cards({ summary, series }) {
  const { precision } = useWorkspace()
  return (
    <div className="kpis">
      {metrics.map(([key, label, type, Icon, hint], i) => {
        const change = changes(series, key, type)
        const rows = series.map((r) => ({ value: r[key] == null ? null : Number(r[key]) }))
        return (
          <article className="panel kpi" key={key}>
            <div className="flex items-center gap-2.5">
              <i className={'tile color' + i}>
                <Icon />
              </i>
              {label}
              <span tabIndex={0} className="hint" aria-label={hint} data-tip={hint}>
                <Info size={14} />
              </span>
            </div>
            <strong data-kpi={key}>{format(summary[key], type, precision)}</strong>
            <div className="row">
              <div className="change">
                {change ? (
                  <>
                    <span
                      className={'pill ' + (change.rate < 0 ? 'red' : 'green')}
                      title={change.period}
                    >
                      {change.label}
                    </span>
                    <span>
                      {month(series.at(-1).period)} vs {month(series.at(-2).period)}
                    </span>
                  </>
                ) : (
                  'Selected period'
                )}
              </div>
              {rows.length > 1 && (
                <div className="spark" aria-hidden="true">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={rows} margin={{ top: 3, left: 2, right: 2, bottom: 3 }}>
                      <YAxis hide domain={['dataMin', 'dataMax']} />
                      <Line
                        dataKey="value"
                        stroke={colors[i]}
                        type="monotone"
                        dot={false}
                        strokeWidth={2}
                        isAnimationActive={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </article>
        )
      })}
    </div>
  )
}

const month = (period) =>
  period.includes('Q')
    ? period
    : new Date(period + '-01T00:00:00').toLocaleString('en', { month: 'short' })
export function Trend({ rows, control }) {
  const [hidden, toggle] = useState('')
  const fields = [
    ['net', 'Net sales'],
    ['contribution', 'Contribution profit'],
  ]
  const years = new Set(rows.map((r) => r.period.slice(0, 4))).size
  return (
    <section className="panel trend">
      <div className="row">
        <h2>Sales & profit</h2>
        {control}
      </div>
      <div className="legend">
        {fields.map(([k, title], i) => (
          <button key={k} aria-pressed={hidden !== k} onClick={() => toggle(hidden === k ? '' : k)}>
            <i style={{ background: colors[i] }} />
            {title}
          </button>
        ))}
      </div>
      {!rows.length ? (
        <p className="empty">No sales in this selection.</p>
      ) : (
        <div className="plot">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={rows.map((r) => ({
                ...r,
                net: Number(r.net),
                contribution: Number(r.contribution),
              }))}
              margin={{ left: 0, right: 16, top: 8, bottom: 0 }}
            >
              <defs>
                {colors.slice(0, 2).map((c, i) => (
                  <linearGradient key={c} id={'wash' + i} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={c} stopOpacity={0.19} />
                    <stop offset="100%" stopColor={c} stopOpacity={0.01} />
                  </linearGradient>
                ))}
              </defs>
              <CartesianGrid vertical={false} strokeDasharray="4 4" stroke="#e5e7f0" />
              <XAxis
                dataKey="period"
                axisLine={false}
                tickLine={false}
                tickMargin={10}
                minTickGap={10}
                tickFormatter={(p) =>
                  month(p) + (years > 1 && !p.includes('Q') ? ' ' + p.slice(2, 4) : '')
                }
              />
              <YAxis
                tickFormatter={compact}
                width={57}
                axisLine={false}
                tickLine={false}
                tickCount={6}
              />
              <Tooltip
                formatter={(value) => format(value)}
                contentStyle={{ borderRadius: 10, border: '1px solid #dedfeb' }}
              />
              {fields.map(([k, title], i) => (
                <Area
                  key={k}
                  hide={hidden === k}
                  name={title}
                  dataKey={k}
                  type="monotone"
                  stroke={colors[i]}
                  strokeWidth={2.6}
                  fill={'url(#wash' + i + ')'}
                  isAnimationActive={false}
                  dot={rows.length === 1}
                  activeDot={{ r: 5 }}
                />
              ))}
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}

function Costs({ summary }) {
  const parts = [
    ['freight', 'Shipping', colors[0]],
    ['fees', 'Payment fees', colors[1]],
    ['fulfilment', 'Fulfilment', '#ffb651'],
  ].map(([key, name, color]) => ({ name, color, value: Number(summary[key]) }))
  const total = parts.reduce((sum, p) => sum + p.value, 0)
  const [active, set] = useState(null)
  return (
    <section className="panel costs">
      <h2>Variable costs</h2>
      {total ? (
        <>
          <div className="cost-ring" onMouseLeave={() => set(null)}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={parts}
                  dataKey="value"
                  innerRadius="74%"
                  outerRadius="98%"
                  startAngle={90}
                  endAngle={-270}
                  onMouseEnter={(_, index) => set(index)}
                  paddingAngle={2}
                  cornerRadius={4}
                  isAnimationActive={false}
                  stroke="none"
                >
                  {parts.map((p, i) => (
                    <Cell
                      key={p.name}
                      fill={p.color}
                      opacity={active === null || active === i ? 1 : 0.55}
                    />
                  ))}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
            <div>
              <span>{parts[active]?.name || 'Total costs'}</span>
              <strong title={format(total)}>{compact(parts[active]?.value ?? total)}</strong>
            </div>
          </div>
          {parts.map((p, i) => (
            <div
              key={p.name}
              className="costrow"
              onMouseEnter={() => set(i)}
              onMouseLeave={() => set(null)}
            >
              <i style={{ background: p.color }} />
              {p.name}
              <b title={format(p.value)}>{format(p.value, 'money', 0)}</b>
              <span>{((100 * p.value) / total).toFixed(1)}%</span>
            </div>
          ))}
        </>
      ) : (
        <p className="empty">No variable costs in this selection.</p>
      )}
    </section>
  )
}

export function MoreMetrics({ data }) {
  const { precision } = useWorkspace()
  return (
    <div className="detailsgrid">
      {extras.map(([key, label, type]) => (
        <div key={key}>
          <span>{label}</span>
          <strong data-kpi={key}>{format(data[key], type, precision)}</strong>
        </div>
      ))}
    </div>
  )
}

export default function Overview({ summary }) {
  const { base, filters } = useWorkspace()
  const [interval, period] = useState('month')
  const monthly = useData(base + '/sales', { ...filters, interval: 'month' }, true)
  const quarterly = useData(
    interval === 'quarter' ? base + '/sales' : null,
    { ...filters, interval: 'quarter' },
    true,
  )
  const products = useData(base + '/products', { ...filters, limit: 5 })
  return (
    <div className="stack">
      <Status task={summary}>
        {({ data }) => (
          <>
            {data.orders === 0 && (
              <p className="notice">No matching orders. Try another filter or a wider date range.</p>
            )}
            <Cards summary={data} series={monthly.value || []} />
            <div className="charts">
              <Status task={interval === 'month' ? monthly : quarterly}>
                {(rows) => (
                  <Trend
                    rows={rows}
                    control={
                      <select
                        aria-label="Trend interval"
                        value={interval}
                        onChange={(e) => period(e.target.value)}
                      >
                        <option value="month">Monthly</option>
                        <option value="quarter">Quarterly</option>
                      </select>
                    }
                  />
                )}
              </Status>
              <Costs summary={data} />
            </div>
            <section className="panel">
              <div className="row pad">
                <h2>Top products by contribution</h2>
                <Link to="/products">
                  View all <ArrowUpRight size={15} />
                </Link>
              </div>
              <Status task={products}>
                {(body) => (
                  <Table
                    sortable={false}
                    rows={body.data.items}
                    columns={[['product', 'Product', 'text'], ...financial]}
                  />
                )}
              </Status>
            </section>
            <details className="panel" open>
              <summary className="row pad">
                <h2>Financial breakdown</h2>
                <ChevronDown size={18} />
              </summary>
              <MoreMetrics data={data} />
            </details>
          </>
        )}
      </Status>
    </div>
  )
}
