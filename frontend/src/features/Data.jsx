import { useState } from 'react'
import { Download, Trash2, Upload } from 'lucide-react'
import { request, root, useData } from '../api/client'
import { Modal, Pager, Status, Table, useWorkspace } from '../components/UI'

function ImportForm({ close }) {
  const { refresh } = useWorkspace()
  const [files, choose] = useState([])
  const [mapping, map] = useState({})
  const [preview, show] = useState()
  const [checked, check] = useState(false)
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const [name, setName] = useState('')
  const [origin, setOrigin] = useState('')
  async function submit(commit) {
    wait(true)
    fail('')
    const form = new FormData()
    files.forEach((file) => form.append('files', file))
    form.append('mapping', JSON.stringify(mapping))
    if (commit) {
      form.append('name', name)
      form.append('synthetic', origin)
    }
    try {
      const body = await request(root + (commit ? '' : '/preview'), { method: 'POST', body: form })
      if (commit) {
        close()
        refresh(body.dataset_id)
      } else {
        show(body)
        check(body.valid)
      }
    } catch (e) {
      fail(e.message)
      check(false)
    } finally {
      wait(false)
    }
  }
  return (
    <Modal title="Import dataset" close={() => !busy && close()}>
      <p>
        Choose one XLSX workbook or ten CSV files named for the required tables. Maximum 12 MiB combined.
        Use offset timestamps and plain values.
      </p>
      <input
        aria-label="Dataset files"
        type="file"
        disabled={busy}
        multiple
        accept=".csv,.xlsx"
        onChange={(e) => {
          choose([...e.target.files])
          map({})
          show(null)
          check(false)
          fail('')
        }}
      />
      <button disabled={!files.length || busy} onClick={() => submit(false)}>
        {busy ? 'Processing…' : 'Preview & validate'}
      </button>
      {error && <p role="alert">{error}</p>}
      {preview && (
        <>
          <div role="status">
            {checked
              ? 'Validation passed.'
              : preview.errors.length
                ? preview.errors.map((issue, i) => (
                    <p className="error" key={i}>
                      {[
                        issue.table,
                        issue.row && 'row ' + issue.row,
                        issue.field,
                        issue.error,
                        issue.tables?.join(', '),
                      ]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                  ))
                : 'Revalidate your mapping.'}
          </div>
          {Object.entries(preview.tables).map(([table, v]) => (
            <details key={table}>
              <summary>
                {table} · {v.count} records · {Object.values(v.missing).reduce((a, b) => a + b, 0)}{' '}
                missing
              </summary>
              <div className="fields">
                {v.columns.map((source) => (
                  <label key={source}>
                    {source}
                    <select
                      disabled={busy}
                      value={mapping[table]?.[source] || source}
                      onChange={(e) => {
                        map({ ...mapping, [table]: { ...mapping[table], [source]: e.target.value } })
                        check(false)
                      }}
                    >
                      {!v.expected.includes(source) && <option value={source}>Map column…</option>}
                      {v.expected.map((target) => (
                        <option key={target}>{target}</option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
              <Table rows={v.sample} sortable={false} />
            </details>
          ))}
          {checked && (
            <>
              <label>
                Dataset name
                <input maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
              </label>
              <label>
                Data origin
                <select value={origin} onChange={(e) => setOrigin(e.target.value)}>
                  <option value="">Select origin</option>
                  <option value="true">Synthetic</option>
                  <option value="false">Real transactions</option>
                </select>
              </label>
              <button
                className="primary"
                disabled={!name.trim() || !origin || busy}
                onClick={() => submit(true)}
              >
                Import dataset
              </button>
            </>
          )}
        </>
      )}
    </Modal>
  )
}

function Records({ table }) {
  const { base } = useWorkspace()
  const [offset, jump] = useState(0)
  const task = useData(base + '/tables/' + table, { offset, limit: 10 })
  return (
    <Status task={task}>
      {(page) => (
        <>
          <Table rows={page.items} sortable={false} />
          <Pager {...page} go={jump} />
        </>
      )}
    </Status>
  )
}

export default function Data() {
  const { base, dataset, refresh } = useWorkspace()
  const [modal, open] = useState('')
  const [error, fail] = useState('')
  const [table, set] = useState('orders')
  const [offset, jump] = useState(0)
  const history = useData('/api/v1/imports', { offset, limit: 10 })
  const close = () => open('')
  async function remove() {
    try {
      await request(base + '?confirm_digest=' + dataset.digest, { method: 'DELETE' })
      close()
      refresh('')
    } catch (e) {
      fail(e.message)
    }
  }
  return (
    <div className="stack">
      <section className="panel">
        <div className="row pad wrap">
          <h2>{dataset?.name || 'Add your first dataset'}</h2>
          <div className="actions">
            <button className="primary" onClick={() => open('import')}>
              <Upload />
              Import dataset
            </button>
            {dataset && (
              <>
                <a className="button" href={base + '/export'}>
                  <Download />
                  Excel
                </a>
                <button className="danger" onClick={() => open('delete')}>
                  <Trash2 />
                  Delete
                </button>
              </>
            )}
          </div>
        </div>
        {dataset && (
          <div className="detailsgrid">
            {Object.entries(dataset.counts).map(([name, n]) => (
              <div key={name}>
                <span>{name.replaceAll('_', ' ')}</span>
                <strong>{n.toLocaleString('en-IN')}</strong>
              </div>
            ))}
          </div>
        )}
      </section>
      {dataset && (
        <section className="panel">
          <div className="row pad">
            <select aria-label="Table" value={table} onChange={(e) => set(e.target.value)}>
              {Object.keys(dataset.counts).map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
            <a className="button" href={base + '/export?table=' + table}>
              <Download />
              CSV
            </a>
          </div>
          <Records table={table} key={table} />
        </section>
      )}
      <section className="panel">
        <h2 className="pad">Import history</h2>
        <Status task={history}>
          {(page) => (
            <>
              <Table
                sortable={false}
                rows={page.items.map((row) => ({
                  date: new Date(row.created_at).toLocaleString('en-IN'),
                  status: row.status,
                  fingerprint: row.digest.slice(0, 14),
                  orders: row.summary.orders,
                  errors: row.summary.errors,
                }))}
              />
              <Pager {...page} go={jump} />
            </>
          )}
        </Status>
      </section>
      {modal === 'import' && <ImportForm close={close} />}
      {modal === 'delete' && (
        <Modal title="Delete dataset?" close={close}>
          <p>
            This permanently removes {dataset.name} and its business records. Import history will remain.
          </p>
          {error && <p role="alert">{error}</p>}
          <div className="row">
            <button onClick={close}>Cancel</button>
            <button className="danger" onClick={remove}>
              Delete permanently
            </button>
          </div>
        </Modal>
      )}
    </div>
  )
}
