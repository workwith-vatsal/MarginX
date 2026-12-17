import { useState } from 'react'
import { ArrowRight, ChevronDown, SearchCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useData } from '../api/client'
import { Status, Tabs, Table, useWorkspace } from '../components/UI'
import { format } from '../format'

const types = { observed: 'Observed costs', estimate: 'Opportunities', comparison: 'Margin gaps' }
const descriptions = {
  observed:
    'Each cost component is counted once. Costs above a benchmark are review amounts, not guaranteed savings.',
  estimate:
    'What-if estimates based on unchanged demand or full conversion. These amounts are separate from observed expenses.',
  comparison:
    'These views can describe the same orders. Do not add them together or to the observed costs.',
}
const badges = { High: 'red', Medium: 'amber', Low: 'green' }
function Finding({ issue, max }) {
  const { precision } = useWorkspace()
  return (
    <details className="finding">
      <summary>
        <div>
          <b>{issue.name}</b>
          <small>{format(issue.orders, 'count')} affected orders</small>
        </div>
        <span className={'pill ' + (badges[issue.severity] || '')}>{issue.severity}</span>
        <div className="impact">
          <b>{format(issue.impact, 'money', precision)}</b>
          <div>
            <i style={{ width: (max ? (100 * Number(issue.impact)) / max : 0) + '%' }} />
          </div>
        </div>
        <ChevronDown size={17} />
      </summary>
      <div className="stack detailbody">
        <p>
          <b>Calculation</b> {issue.evidence}
        </p>
        {issue.orders > 0 && (
          <>
            <div className="scopegrid">
              <p>
                <b>Products by affected lines</b>
                {issue.products.join(', ')}
              </p>
              <p>
                <b>States by affected lines</b>
                {issue.regions.join(', ')}
              </p>
            </div>
            {issue.groups.length > 0 && (
              <Table
                rows={issue.groups}
                columns={[
                  ['label', 'Group', 'text'],
                  ['net', 'Net sales'],
                  ['contribution', 'Contribution'],
                  ['margin', 'Margin', 'percent'],
                  ['gap', 'Gap'],
                ]}
              />
            )}
            <div className="scopegrid">
              <p>
                <b>Possible cause</b>
                {issue.cause}
              </p>
              <p>
                <b>Management action</b>
                {issue.action}
              </p>
            </div>
          </>
        )}
      </div>
    </details>
  )
}
function Findings({ data }) {
  const [kind, choose] = useState('observed')
  const { precision } = useWorkspace()
  const rows = data.issues.filter((i) => i.kind === kind)
  const top = rows[0]
  return (
    <div className="stack">
      <section className="panel detailsgrid">
        <div>
          <span>Observed costs flagged</span>
          <strong data-kpi="observed">{format(data.observed, 'money', precision)}</strong>
        </div>
        <div>
          <span>Distinct affected orders</span>
          <strong>{format(data.observed_orders, 'count')}</strong>
        </div>
        <div>
          <span>Baseline contribution</span>
          <strong>{format(data.baseline.contribution, 'money', precision)}</strong>
        </div>
      </section>
      <div className="row wrap">
        <Tabs active={kind} values={types} change={choose} />
        <Link className="button" to="/simulator">
          Test a scenario <ArrowRight />
        </Link>
      </div>
      {data.baseline.orders === 0 && <p className="notice">No matching orders. Widen your filters.</p>}
      {Number(top.impact) > 0 && (
        <section className="focusbox">
          <SearchCheck />
          <div>
            <h2>Review first · {top.name}</h2>
            <p>{top.action}</p>
          </div>
        </section>
      )}
      <section className="panel">
        <div className="pad">
          <h2>{types[kind]}</h2>
          <p>{descriptions[kind]}</p>
        </div>
        {rows.map((issue) => (
          <Finding key={issue.code} issue={issue} max={Number(top.impact)} />
        ))}
      </section>
      <p>
        Ranked by amount within each view. High starts at 1% of filtered net sales and medium at 0.25%.
        Positive amounts with no sales are high. Thresholds are review assumptions. Expand a finding for
        its calculation, affected groups and suggested action.
      </p>
    </div>
  )
}
export default function Leakage() {
  const { base, filters } = useWorkspace()
  const task = useData(base + '/leakage', filters)
  return <Status task={task}>{(body) => <Findings data={body.data} />}</Status>
}
