import { createContext, useContext, useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowDownUp,
  ChevronLeft,
  ChevronRight,
  LoaderCircle,
  X,
  Package,
  Headphones,
  Backpack,
  LampDesk,
  BatteryCharging,
  BottleWine,
  Shirt,
} from 'lucide-react'
import { format } from '../format'

export const Workspace = createContext(null)
export const useWorkspace = () => useContext(Workspace)

export function Status({ task, children }) {
  if (task.error)
    return (
      <div className="notice" role="alert">
        <AlertCircle size={18} />
        {task.error}
        <button onClick={task.retry}>Retry</button>
      </div>
    )
  if (!task.value)
    return (
      <div className="waiting" role="status">
        <LoaderCircle className="animate-spin" size={18} /> Loading…
      </div>
    )
  return children(task.value)
}

export function Modal({ title, close, children }) {
  const ref = useRef(null)
  useEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="stack">
        <div className="row">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}

export function Tabs({ values, active, change }) {
  return (
    <div className="tabs">
      {Object.entries(values).map(([id, label]) => (
        <button key={id} aria-pressed={active === id} onClick={() => change(id)}>
          {label}
        </button>
      ))}
    </div>
  )
}

export function Pager({ offset, total, limit, go }) {
  if (total <= limit) return null
  return (
    <div className="pager">
      <span>
        {offset + 1}–{Math.min(offset + limit, total)} of {total}
      </span>
      <button aria-label="Previous page" disabled={!offset} onClick={() => go(offset - limit)}>
        <ChevronLeft />
      </button>
      <button
        aria-label="Next page"
        disabled={offset + limit >= total}
        onClick={() => go(offset + limit)}
      >
        <ChevronRight />
      </button>
    </div>
  )
}

export const financial = [
  ['net', 'Net sales'],
  ['contribution', 'Contribution profit'],
  ['margin', 'Margin', 'percent'],
  ['orders', 'Orders', 'count'],
  ['return_rate', 'Return rate', 'percent'],
]
function Product({ name }) {
  const options = [
    [/backpack/i, Backpack],
    [/charger/i, BatteryCharging],
    [/lamp/i, LampDesk],
    [/bottle/i, BottleWine],
    [/earbud/i, Headphones],
    [/kurta|jeans|tee/i, Shirt],
  ]
  const index = options.findIndex(([regex]) => regex.test(name))
  const Icon = options[index]?.[1] || Package
  return (
    <span className="product">
      <i className={'tile color' + ((index + 4) % 4)}>
        <Icon />
      </i>
      {name}
    </span>
  )
}

export function Table({ rows, columns, size = 10, sortable = true }) {
  const { precision } = useWorkspace()
  const [start, go] = useState(0)
  const [sort, order] = useState({})
  const cols =
    columns || Object.keys(rows[0] || {}).map((key) => [key, key.replaceAll('_', ' '), 'text'])
  const selected = cols.find(([key]) => key === sort.key)
  if (!rows.length) return <p className="empty">No matching records.</p>
  const ordered = selected
    ? [...rows].sort((a, b) => {
        const l = a[sort.key],
          r = b[sort.key]
        if (l == null || r == null) return Number(l == null) - Number(r == null)
        return (
          sort.dir *
          (selected[2] === 'text' ? String(l).localeCompare(String(r)) : Number(l) - Number(r))
        )
      })
    : rows
  const offset = start >= rows.length ? 0 : start
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {cols.map(([key, label, type]) => (
                <th
                  key={key}
                  aria-sort={
                    selected && sort.key === key
                      ? sort.dir === 1
                        ? 'ascending'
                        : 'descending'
                      : undefined
                  }
                >
                  {sortable ? (
                    <button
                      onClick={() => {
                        go(0)
                        order({ key, dir: sort.key === key ? -sort.dir : type === 'text' ? 1 : -1 })
                      }}
                    >
                      {label}
                      <ArrowDownUp size={12} />
                    </button>
                  ) : (
                    label
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ordered.slice(offset, offset + size).map((row, i) => (
              <tr key={i}>
                {cols.map(([key, , type]) => (
                  <td key={key}>
                    {key === 'product' ? (
                      <Product name={row[key]} />
                    ) : key === 'margin' && row[key] != null ? (
                      <span
                        className={
                          'pill ' +
                          (Number(row[key]) < 0 ? 'red' : row.high_sales_low_margin ? 'amber' : 'green')
                        }
                      >
                        {format(row[key], type)}
                      </span>
                    ) : (
                      format(row[key], type, precision)
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pager offset={offset} total={rows.length} limit={size} go={go} />
    </>
  )
}
