import { useEffect, useRef, useState } from 'react'
import { Download, FileText, FileSpreadsheet, Table2, Boxes, LoaderCircle } from 'lucide-react'
import { query, useData } from '../api/client'
import { Status, Table, financial, useWorkspace } from '../components/UI'
import { format } from '../format'
import '../reports.css'

const formats = [
  ['pdf', 'Management review', 'Three-page executive brief with priorities and actions', FileText],
  [
    'xlsx',
    'Analysis workbook',
    'Nine worksheets with financial and operational detail',
    FileSpreadsheet,
  ],
  ['csv', 'Report data', 'Long-format records for analysis and reconciliation', Table2],
  ['zip', 'Power BI package', 'Seven CSV tables, DAX measures and setup guide', Boxes],
]

function Downloads() {
  const { base, filters } = useWorkspace()
  const [busy, set] = useState('')
  const [error, fail] = useState('')
  const job = useRef(null)
  useEffect(() => () => job.current?.abort(), [])
  async function download(kind) {
    const controller = new AbortController()
    job.current = controller
    set(kind)
    fail('')
    try {
      const res = await fetch(query(base + '/reports/' + kind, filters), { signal: controller.signal })
      if (!res.ok) throw new Error('Could not generate the report. Check the filters and retry.')
      const file = res.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1]
      if (!file?.endsWith('.' + kind))
        throw new Error('Unexpected file response. Check the API connection.')
      const blob = await res.blob()
      const link = document.createElement('a')
      link.download = file
      link.href = URL.createObjectURL(blob)
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 1000)
    } catch (e) {
      if (!controller.signal.aborted) fail(e.message)
    } finally {
      set('')
    }
  }
  return (
    <>
      <div className="report-options">
        {formats.map(([kind, name, detail, Icon], i) => (
          <button key={kind} disabled={!!busy} onClick={() => download(kind)}>
            <i className={'tile color' + i}>
              <Icon />
            </i>
            <span>
              <b>{name}</b>
              <small>{detail}</small>
            </span>
            <span className="report-kind">
              {kind.toUpperCase()}
              {busy === kind ? <LoaderCircle className="animate-spin" /> : <Download />}
            </span>
          </button>
        ))}
      </div>
      {busy && <p role="status">Generating {busy.toUpperCase()} for the current selection…</p>}
      {error && <p role="alert">{error}</p>}
    </>
  )
}

function Preview({ report }) {
  const { precision } = useWorkspace()
  const { source, baseline, issues } = report
  if (!baseline.orders)
    return <p className="notice">No orders match. Widen your selection to generate a report.</p>
  const priorities = issues.filter((r) => r.kind === 'observed' && Number(r.impact) > 0).slice(0, 3)
  return (
    <div className="stack">
      <section className="panel pad stack">
        <div className="row wrap">
          <h2>Export this selection</h2>
          <span className="pill green">
            {source.origin} · {source.first_day} – {source.last_day}
          </span>
        </div>
        <Downloads />
        <p>
          {source.dataset} · {format(baseline.orders, 'count')} orders · {source.filters}. Reports use
          original order dates in IST. Estimates from the simulator are excluded.
        </p>
      </section>
      <section className="panel">
        <h2 className="pad">Management summary</h2>
        <div className="detailsgrid report-totals">
          {['net', 'gross_profit', 'contribution', 'margin'].map((k, i) => (
            <div key={k}>
              <span>
                {['Net sales', 'Gross profit', 'Contribution profit', 'Contribution margin'][i]}
              </span>
              <strong data-kpi={k}>
                {format(baseline[k], k === 'margin' ? 'percent' : 'money', precision)}
              </strong>
            </div>
          ))}
        </div>
        <div className="pad stack">
          <p>
            {format(report.observed, 'money', precision)} in costs flagged across{' '}
            {format(report.observed_orders, 'count')} distinct orders. These costs already reduce
            contribution. Savings are uncertain.
          </p>
          {priorities.map((risk, i) => (
            <div className="priority" key={risk.code}>
              <i className="tile color0">{i + 1}</i>
              <div>
                <b>{risk.name}</b>
                <p>{risk.action}</p>
              </div>
              <b>{format(risk.impact, 'money', precision)}</b>
            </div>
          ))}
        </div>
      </section>
      {['products', 'regions'].map((group) => (
        <section className="panel" key={group}>
          <h2 className="pad">{group === 'products' ? 'Products' : 'States'} by contribution</h2>
          <Table
            sortable={false}
            rows={report[group].slice(0, 5)}
            columns={[
              group === 'products' ? ['product', 'Product', 'text'] : ['state', 'State', 'text'],
              ...financial,
            ]}
          />
        </section>
      ))}
    </div>
  )
}

export default function Reports() {
  const { base, filters } = useWorkspace()
  const task = useData(base + '/reports', filters)
  return <Status task={task}>{(body) => <Preview report={body.data} />}</Status>
}
