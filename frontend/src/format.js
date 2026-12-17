export function format(value, type = 'money', precision = 2) {
  if (value == null || value === '') return '—'
  if (type === 'text') return String(value)
  const digits = type === 'count' ? 0 : type === 'money' ? precision : 2
  const amount = new Intl.NumberFormat('en-IN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    ...(type === 'money' ? { style: 'currency', currency: 'INR' } : {}),
  }).format(String(value))
  return amount + (type === 'percent' ? '%' : '')
}

export function compact(value) {
  const n = Math.abs(value)
  const [unit, suffix] = n >= 1e7 ? [1e7, 'Cr'] : n >= 1e5 ? [1e5, 'L'] : n >= 1e3 ? [1e3, 'K'] : [1, '']
  return (value < 0 ? '−' : '') + '₹' + +(n / unit).toFixed(1) + suffix
}

export function istDate(date) {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Kolkata' }).format(new Date(date))
}
export function dateLabel(date) {
  return new Date(date + 'T00:00:00').toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export function exportCSV(name, rows) {
  if (!rows.length) return
  const keys = Object.keys(rows[0])
  function cell(v) {
    const text = String(v ?? '')
    const safe = /^[\s]*[=+@-]/.test(text) && !/^-\d+(\.\d+)?$/.test(text) ? "'" + text : text
    return '"' + safe.replaceAll('"', '""') + '"'
  }
  const csv = [keys, ...rows.map((r) => keys.map((k) => r[k]))]
    .map((row) => row.map(cell).join(','))
    .join('\r\n')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' }))
  link.download = 'MarginX-' + name + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
