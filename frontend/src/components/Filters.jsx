import { useState } from 'react'
import { CalendarDays, ChevronDown, SlidersHorizontal, X } from 'lucide-react'
import { useData } from '../api/client'
import { dateLabel, istDate } from '../format'
import { Modal, useWorkspace } from './UI'

function Choices({ path, fields, draft, update }) {
  const task = useData(path, {}, true)
  return (
    <>
      {fields.map(([key, label, field]) => {
        const options = new Map((task.value || []).map((row) => [String(row[key]), row[field || key]]))
        return (
          <label key={key}>
            {label}
            <select name={key} value={draft[key] || ''} onChange={(e) => update(key, e.target.value)}>
              <option value="">{task.loading ? 'Loading…' : 'All'}</option>
              {[...options].map(([v, text]) => (
                <option key={v} value={v}>
                  {text}
                </option>
              ))}
            </select>
          </label>
        )
      })}
      {task.error && <p role="alert">{task.error}</p>}
    </>
  )
}

export default function Filters() {
  const { base, filters, apply, dataset, setProductName } = useWorkspace()
  const [mode, open] = useState('')
  const [draft, set] = useState({})
  const update = (k, v) => set({ ...draft, [k]: v })
  const close = () => open('')
  const show = (name) => {
    set(filters)
    open(name)
  }
  const date = mode === 'Date range'
  const first = filters.start || istDate(dataset.first_order)
  const last = filters.end || istDate(dataset.last_order)
  const count = Object.keys(filters).filter((k) => !['start', 'end'].includes(k)).length
  return (
    <>
      <button onClick={() => show('Date range')}>
        <CalendarDays />
        {dateLabel(first)} – {dateLabel(last)} <ChevronDown size={14} />
      </button>
      <button onClick={() => show('Filters')}>
        <SlidersHorizontal />
        Filters{count ? ' (' + count + ')' : ''}
      </button>
      {Object.keys(filters).length > 0 && (
        <button aria-label="Clear filters" title="Clear all filters" onClick={() => apply({})}>
          <X />
        </button>
      )}
      {mode && (
        <Modal title={mode} close={close}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault()
              const product = e.currentTarget.elements.namedItem('product_id')
              if (product) setProductName(product.selectedOptions[0]?.textContent || '')
              apply(Object.fromEntries(Object.entries(draft).filter(([, v]) => v)))
              close()
            }}
          >
            <div className="fields">
              {['start', 'end'].map((key) => (
                <label key={key}>
                  {key === 'start' ? 'From' : 'Through'}
                  <input
                    type="date"
                    value={draft[key] || ''}
                    min={key === 'end' ? draft.start : undefined}
                    max={key === 'start' ? draft.end : undefined}
                    onChange={(e) => update(key, e.target.value)}
                  />
                </label>
              ))}
              {!date && (
                <>
                  <Choices
                    path={base + '/tables/products'}
                    fields={[
                      ['product_id', 'Product', 'name'],
                      ['category', 'Category'],
                    ]}
                    {...{ draft, update }}
                  />
                  <Choices
                    path={base + '/tables/locations'}
                    fields={[
                      ['state', 'State'],
                      ['city', 'City'],
                    ]}
                    {...{ draft, update }}
                  />
                  {Object.entries({
                    status: ['delivered', 'returned', 'failed', 'cancelled'],
                    method: ['cod', 'prepaid'],
                  }).map(([key, options]) => (
                    <label key={key}>
                      {key === 'method' ? 'Payment method' : 'Order status'}
                      <select value={draft[key] || ''} onChange={(e) => update(key, e.target.value)}>
                        <option value="">All</option>
                        {options.map((v) => (
                          <option key={v} value={v}>
                            {v === 'cod' ? 'COD' : v}
                          </option>
                        ))}
                      </select>
                    </label>
                  ))}
                </>
              )}
            </div>
            <p>
              Dates include both endpoints in Indian Standard Time. Blank dates include all available
              history.
            </p>
            <div className="row">
              <button type="button" onClick={() => set(date ? { ...draft, start: '', end: '' } : {})}>
                Reset
              </button>
              <button className="primary">Apply filters</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
