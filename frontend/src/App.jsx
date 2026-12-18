import { lazy, Suspense, useEffect, useState } from 'react'
import { Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  Box,
  ChevronDown,
  Database,
  Download,
  FileText,
  LayoutDashboard,
  MapPinned,
  Menu,
  Settings2,
  SlidersHorizontal,
  Users,
  TrendingUp,
  X,
  RefreshCw,
} from 'lucide-react'
import { guest, invalidate, root, useData } from './api/client'
import { Workspace, useWorkspace } from './components/UI'
import Filters from './components/Filters'
import { Analysis, Customers } from './features/Analysis'
import Data from './features/Data'
import Leakage from './features/Leakage'
import Simulator from './features/Simulator'
import Reports from './features/Reports'
import RecoveryCodes from './features/RecoveryCodes'
import './decisions.css'
import { exportCSV } from './format'

const pages = [
  ['', 'Overview', LayoutDashboard],
  ['leakage', 'Profit Leakage', Activity],
  ['sales', 'Sales Intelligence', TrendingUp],
  ['products', 'Product Analytics', Box],
  ['customers', 'Customer Intelligence', Users],
  ['regions', 'Regional Analytics', MapPinned],
  ['simulator', 'Decision Simulator', SlidersHorizontal],
  ['reports', 'Reports', FileText],
  ['data', 'Data Management', Database],
  ['settings', 'Settings', Settings2],
].filter(([path]) => !guest || path !== 'data')
const selectionKey = guest ? 'mx-demo-dataset' : 'mx-dataset'
const Overview = lazy(() => import('./features/Overview'))
function Sidebar({ items, choose, hide, visible }) {
  const { dataset, refresh } = useWorkspace()
  return (
    <>
      {visible && <button className="shade" aria-label="Close navigation" onClick={hide} />}
      <aside className={visible ? 'visible' : ''}>
        <div className="row">
          <Link className="brand" to="/" onClick={hide}>
            <svg width="34" height="34" viewBox="0 0 36 36" aria-hidden="true">
              <rect width="36" height="36" rx="10" fill="#6752ed" />
              <path d="M7 25V14l7-5v16zm10 0V15l6-5v15zm9 0V13l4-3v15z" fill="white" />
              <path d="M14 9l6 4-3 3-3-2z" fill="#c4baff" />
            </svg>
            Margin<span>X</span>
          </Link>
          <button className="mobile" aria-label="Close menu" onClick={hide}>
            <X />
          </button>
        </div>
        {dataset && (
          <div className="switch">
            <Database size={17} />
            <div>
              <b>{dataset.name}</b>
              <small>{dataset.synthetic ? 'Synthetic data' : 'Uploaded data'}</small>
            </div>
            {!guest && <ChevronDown size={15} />}
            {!guest && <select
              aria-label="Active dataset"
              value={dataset.dataset_id}
              onChange={(e) => {
                choose(e.target.value)
                hide()
              }}
            >
              {items.map((v) => (
                <option value={v.dataset_id} key={v.dataset_id}>
                  {v.name}
                </option>
              ))}
            </select>}
          </div>
        )}
        <nav>
          {pages.map(([path, label, Icon], i) => (
            <div key={path}>
              {{ 0: 'Intelligence', 6: 'Tools', 8: 'Workspace' }[i] && (
                <h3>{{ 0: 'Intelligence', 6: 'Tools', 8: 'Workspace' }[i]}</h3>
              )}
              <NavLink className="nav" to={'/' + path} end onClick={hide}>
                <Icon />
                {label}
              </NavLink>
            </div>
          ))}
        </nav>
        <div className="foot">
          <i />
          {guest ? 'Read-only demo' : import.meta.env.VITE_HOSTED ? 'Administrator' : 'Local workspace'}
          <button
            className="icon"
            title="Refresh data"
            aria-label="Refresh data"
            onClick={() => refresh(dataset?.dataset_id)}
          >
            <RefreshCw />
          </button>
        </div>
      </aside>
    </>
  )
}

function Settings() {
  const { precision, setPrecision, refresh, dataset } = useWorkspace()
  return (
    <section className="panel pad stack">
      <h2>Display preferences</h2>
      <label>
        Currency display
        <select value={precision} onChange={(e) => setPrecision(Number(e.target.value))}>
          <option value="2">Indian rupees with paise</option>
          <option value="0">Rounded rupees</option>
        </select>
      </label>
      <p>This browser remembers your preference. CSV exports retain the original amounts.</p>
      <h2>Workspace</h2>
      <p>{import.meta.env.VITE_HOSTED ? 'Hosted' : 'Local'} PostgreSQL · INR · Asia/Kolkata · Metric definitions 002</p>
      <div className="actions">
        {guest ? <a className="button" href="https://github.com/workwith-vatsal/MarginX" target="_blank" rel="noreferrer">
          View project
        </a> : <a className="button" href="/docs" target="_blank" rel="noreferrer">
          API documentation
        </a>}
        <button onClick={() => refresh(dataset?.dataset_id)}>
          <RefreshCw />
          Refresh data
        </button>
      </div>
      <p>Reports use the selected dataset and filters. Money is exported at source precision.</p>
      {!guest && import.meta.env.VITE_HOSTED === 'true' && (
        <>
          <RecoveryCodes />
          <form action="/auth/logout" method="post"><button type="submit">Sign out</button></form>
        </>
      )}
    </section>
  )
}
function Export({ task }) {
  const { filters, dataset } = useWorkspace()
  return (
    <button
      className="primary"
      aria-label="Export CSV"
      disabled={!task.value}
      title="Download filtered financial summary as CSV"
      onClick={() =>
        exportCSV((dataset.synthetic ? 'Synthetic-' : '') + 'overview', [
          {
            dataset: dataset.name,
            synthetic: dataset.synthetic,
            currency: 'INR',
            ...filters,
            ...task.value.data,
          },
        ])
      }
    >
      <Download />
      <span>Export CSV</span>
    </button>
  )
}

function Shell({ items, choose, refresh, dataset }) {
  const [visible, menu] = useState(false)
  const [filters, apply] = useState({})
  const [productName, setProductName] = useState('')
  const [precision, set] = useState(localStorage.getItem('mx-digits') === '0' ? 0 : 2)
  const { pathname } = useLocation()
  const [, title] = pages.find(([path]) => '/' + path === pathname) || pages[0]
  const analytical = dataset && !['/data', '/settings'].includes(pathname)
  useEffect(() => {
    document.title = title + ' · MarginX'
    window.scrollTo(0, 0)
  }, [title])
  const base = dataset ? root + '/' + dataset.dataset_id : null
  const summary = useData(base && pathname === '/' ? base + '/overview' : null, filters)
  const labels = Object.entries(filters)
    .filter(([k]) => !['start', 'end'].includes(k))
    .map(([k, v]) => (k === 'product_id' ? productName || 'Product ' + v : v === 'cod' ? 'COD' : v))
  return (
    <Workspace.Provider
      value={{
        dataset,
        base,
        filters,
        apply,
        precision,
        refresh,
        setProductName,
        setPrecision: (value) => {
          set(value)
          localStorage.setItem('mx-digits', value)
        },
      }}
    >
      <Sidebar {...{ items, choose, visible }} hide={() => menu(false)} />
      <main>
        <header>
          <div>
            <div className="flex items-center gap-2">
              <button className="mobile" aria-label="Menu" onClick={() => menu(true)}>
                <Menu />
              </button>
              <h1>{pathname === '/' ? 'Executive overview' : title}</h1>
            </div>
            {analytical && (
              <p>
                {dataset.synthetic ? 'Synthetic data' : 'Uploaded data'} · INR ·{' '}
                {labels.join(' · ') || 'All orders'}
              </p>
            )}
          </div>
          {analytical && (
            <div className="actions">
              <Filters />
              {pathname === '/' && <Export task={summary} />}
            </div>
          )}
        </header>
        <div key={JSON.stringify(filters)}>
          {!dataset && pathname !== '/settings' ? (
            guest ? <p role="alert">The synthetic demo is temporarily unavailable.</p> : <Data />
          ) : (
            <Routes>
              <Route
                path="/"
                element={
                  <Suspense fallback={<div className="waiting">Loading dashboard…</div>}>
                    <Overview summary={summary} />
                  </Suspense>
                }
              />
              {['sales', 'products', 'regions'].map((page) => (
                <Route key={page} path={'/' + page} element={<Analysis key={page} page={page} />} />
              ))}
              <Route path="/customers" element={<Customers />} />
              <Route path="/leakage" element={<Leakage />} />
              <Route path="/simulator" element={<Simulator />} />
              <Route path="/reports" element={<Reports />} />
              {!guest && <Route path="/data" element={<Data />} />}
              <Route path="/settings" element={<Settings />} />
              <Route path="*" element={<Navigate replace to="/" />} />
            </Routes>
          )}
        </div>
      </main>
    </Workspace.Provider>
  )
}
function Catalog({ refresh }) {
  const catalog = useData(root, {}, true)
  const [selected, set] = useState(localStorage.getItem(selectionKey))
  const items = catalog.value || []
  const id = items.find((d) => d.dataset_id === selected)?.dataset_id || items[0]?.dataset_id
  const detail = useData(id ? root + '/' + id : null)
  function choose(uid) {
    localStorage.setItem(selectionKey, uid)
    set(uid)
  }
  if (catalog.error || (id && detail.error))
    return (
      <main className="startup">
        <h1>MarginX</h1>
        <p role="alert">{catalog.error || detail.error}</p>
        <button onClick={() => refresh('')}>Reconnect</button>
      </main>
    )
  if (!catalog.value || (id && !detail.value))
    return (
      <div className="startup" role="status">
        <BarChart3 />
        Opening MarginX…
      </div>
    )
  return <Shell key={id} {...{ items, choose, refresh }} dataset={detail.value} />
}
export default function App() {
  const [generation, reset] = useState(0)
  return (
    <Catalog
      key={generation}
      refresh={(id) => {
        invalidate()
        localStorage.setItem(selectionKey, id || '')
        reset((g) => g + 1)
      }}
    />
  )
}
