export const numeric = value => (typeof value === 'number' || typeof value === 'string' && value.trim() !== '') && Number.isFinite(Number(value))
export function format(value, kind, currency) {
  if (!numeric(value)) return 'Unavailable'
  const amount = new Intl.NumberFormat('en-GB', { maximumFractionDigits: kind === 'money' ? 2 : 1 }).format(Number(value))
  return kind === 'money' ? `${currency || ''} ${amount}`.trim() : amount
}

/**
 * UX-14: the six-month trend as paired bars on one shared scale, so a month's signed sales and
 * receipts can be compared. The server marks the current month with a trailing "*" (month to
 * date); it is returned as `partial`. A missing figure has no bar and stays unavailable.
 */
export function pairedMonths(months) {
  const value = (v) => (numeric(v) ? Number(v) : null)
  const rows = (months || []).map((m) => ({
    label: String(m.label ?? '').replace(/\*$/, ''),
    partial: String(m.label ?? '').endsWith('*'),
    sales: value(m.sales_value),
    received: value(m.received),
  }))
  const top = Math.max(0, ...rows.flatMap((r) => [r.sales, r.received]).filter((v) => v !== null).map(Math.abs))
  const height = (v) => (v === null || !top ? 0 : Math.max(2, (Math.abs(v) / top) * 100))
  return rows.map((r) => ({ ...r, salesHeight: height(r.sales), receivedHeight: height(r.received) }))
}
