import { useState } from 'react'
import { Calculator, Plus, RotateCcw, X } from 'lucide-react'
import { query, request, useData } from '../api/client'
import { Status, useWorkspace } from '../components/UI'
import { format } from '../format'

const controls = [
  ['discount_rate', 'Discount rate', '%', 0, 100],
  ['shipping', 'Shipping per dispatch', '₹', 0, 100000000],
  ['return_rate', 'Return rate', '%', 0, 100],
  ['cod_failure_rate', 'COD failure rate', '%', 0, 100],
  ['cost_change', 'Product cost change', '%', -100, 500],
  ['fee_change', 'Payment fee change', '%', -100, 500],
]
const metrics = [
  ['contribution', 'Contribution profit'],
  ['delta', 'Profit change'],
  ['change_pct', 'Change', 'percent'],
  ['margin', 'Contribution margin', 'percent'],
  ['gross', 'Gross sales'],
  ['discounts', 'Discounts'],
  ['refunds', 'Refunds'],
  ['net', 'Net sales'],
  ['cogs', 'Cost of goods sold'],
  ['gross_profit', 'Gross profit'],
  ['freight', 'Shipping'],
  ['fulfilment', 'Fulfilment'],
  ['fees', 'Payment fees'],
  ['delivered', 'Expected deliveries', 'number'],
  ['returned', 'Expected returns', 'number'],
  ['failed_cod', 'Expected COD failures', 'number'],
]

function Comparison({ baseline, estimates }) {
  const { precision } = useWorkspace()
  const best = [...estimates].sort((a, b) => Number(b.delta) - Number(a.delta))[0]
  return (
    <section className="panel comparison">
      <div className="pad">
        <h2>Contribution comparison</h2>
        {best ? (
          <p role="status">
            {Number(best.delta) > 0
              ? best.name +
                ' has the highest estimated contribution. Test the assumptions before rollout.'
              : 'No tested option improves baseline profit. Review the cost and volume assumptions.'}
          </p>
        ) : (
          <p>Run a scenario to compare estimated results with the observed baseline.</p>
        )}
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Measure</th>
              <th>Baseline</th>
              {estimates.map((r) => (
                <th key={r.name}>{r.name} · estimate</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {metrics.map(([key, label, type]) => (
              <tr key={key}>
                <td>{label}</td>
                <td>{format(baseline[key], type, precision)}</td>
                {estimates.map((r) => (
                  <td key={r.name} data-estimate={key}>
                    <span
                      className={
                        ['delta', 'change_pct'].includes(key) && Number(r[key]) !== 0
                          ? 'pill ' + (r[key] > 0 ? 'green' : 'red')
                          : ''
                      }
                    >
                      {format(r[key], type, precision)}
                    </span>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function Runner({ setup }) {
  const { base, filters } = useWorkspace()
  const { baseline, inputs, enabled } = setup
  const makeCase = (n) => ({
    name: 'Plan ' + n,
    ...Object.fromEntries(controls.map(([key]) => [key, inputs[key] ?? ''])),
  })
  const [plans, setPlans] = useState(() => [makeCase(1)])
  const [index, select] = useState(0)
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const [estimates, show] = useState([])
  const plan = plans[index]
  function replace(next, active = index) {
    setPlans(next)
    select(active)
    show([])
    fail('')
  }
  function edit(key, value) {
    replace(plans.map((row, i) => (i === index ? { ...row, [key]: value } : row)))
  }
  function add() {
    let n = plans.length + 1
    while (plans.some((p) => p.name.trim().toLowerCase() === 'plan ' + n)) n++
    replace([...plans, makeCase(n)], plans.length)
  }
  async function run(e) {
    e.preventDefault()
    const scenarios = plans.map((row) =>
      Object.fromEntries(Object.entries(row).filter(([key]) => key === 'name' || enabled[key])),
    )
    if (new Set(plans.map((p) => p.name.trim().toLowerCase())).size !== plans.length) {
      fail('Use a distinct name for each plan.')
      return
    }
    wait(true)
    fail('')
    try {
      const response = await request(query(base + '/scenarios', filters), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenarios }),
      })
      show(response.data.estimates)
    } catch (e) {
      fail(e.message)
    } finally {
      wait(false)
    }
  }
  const valid = plans.every(
    (p) =>
      p.name.trim() &&
      controls.every(
        ([key, , , min, max]) =>
          !enabled[key] || (p[key] !== '' && Number(p[key]) >= min && Number(p[key]) <= max),
      ),
  )
  return (
    <div className="stack">
      <div className="row wrap">
        <div className="tabs">
          {plans.map((p, i) => (
            <button key={i} disabled={busy} aria-pressed={i === index} onClick={() => select(i)}>
              {p.name || 'Unnamed'}
            </button>
          ))}
        </div>
        <button disabled={plans.length >= 4 || busy} onClick={add}>
          <Plus />
          Add scenario
        </button>
      </div>
      {!baseline.orders && (
        <p className="notice">No matching orders. Adjust your filters to model a scenario.</p>
      )}
      <div className="modelgrid">
        <form className="panel pad stack" onSubmit={run}>
          <div className="row">
            <h2>Assumptions</h2>
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                replace(plans.map((r, i) => (i === index ? { ...makeCase(i + 1), name: r.name } : r)))
              }
            >
              <RotateCcw />
              Reset
            </button>
          </div>
          <label>
            Scenario name
            <input
              maxLength={60}
              value={plan.name}
              disabled={busy}
              required
              onChange={(e) => edit('name', e.target.value)}
            />
          </label>
          {controls.map(([key, label, unit, min, max]) => (
            <label className="control" key={key}>
              <span>
                {label} ({unit})
                <small>
                  {enabled[key] ? 'Baseline ' + inputs[key] : 'Insufficient data in selection'}
                </small>
              </span>
              <input
                aria-label={label}
                type="number"
                min={min}
                max={max}
                step="0.01"
                value={plan[key]}
                required
                disabled={!enabled[key] || busy}
                onChange={(e) => edit(key, e.target.value)}
              />
            </label>
          ))}
          {error && <p role="alert">{error}</p>}
          <button className="primary" disabled={busy || !valid || !baseline.orders}>
            <Calculator />
            {busy ? 'Calculating…' : plans.length > 1 ? 'Compare scenarios' : 'Run scenario'}
          </button>
          {plans.length > 1 && (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                replace(
                  plans.filter((_, i) => i !== index),
                  0,
                )
              }
            >
              <X />
              Remove selected plan
            </button>
          )}
          <p>
            Compare up to four plans. Changes clear estimates. Leaving this screen or applying filters
            clears the plans.
          </p>
        </form>
        <div className="stack">
          <Comparison baseline={baseline} estimates={estimates} />
          <section className="panel pad stack">
            <h2>How to read the estimates</h2>
            <p>
              Order demand, cancellations and non-COD failures stay fixed. Changes to COD failures shift
              expected deliveries. Returns are then applied to those deliveries using the selected
              orders’ average costs and sales. Expected counts may be fractional.
            </p>
            <p>
              Discounts target a share of gross sales, with the same refund share of paid merchandise. A
              shipping override replaces total freight per dispatched order, including reverse journeys.
              Product costs and processing fees are relative changes. Unchanged inputs preserve the
              original rates.
            </p>
            <p>
              Profit change is measured against the absolute baseline contribution. Zero denominators
              show a dash. The model does not predict demand or customer behaviour.
            </p>
          </section>
        </div>
      </div>
    </div>
  )
}
export default function Simulator() {
  const { base, filters } = useWorkspace()
  const task = useData(base + '/scenarios', filters)
  return <Status task={task}>{(body) => <Runner setup={body.data} />}</Status>
}
