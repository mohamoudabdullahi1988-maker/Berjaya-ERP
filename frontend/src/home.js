// The live part of Home (29 Nov 2026, UX-07 first part): headline figures, what needs attention and
// the six-month trend, all from the server's dashboard answer (api/staff_dashboard.get_dashboard).
// Nothing is added up here; a figure the server withholds stays "Unavailable", never zero.
import { pairedMonths } from './dashboard.js'

/** "Good morning, Amina" from the hour of the day and the user's full name. */
export function greeting(hour, fullName) {
  const part = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'
  const first = typeof fullName === 'string' ? fullName.trim().split(/\s+/)[0] : ''
  return first ? `${part}, ${first}` : part
}

// Management figures, in reading order. Keys are the server's executive.metrics keys.
export const HEADLINES = [
  ['sales_value', 'Signed sales', 'money'],
  ['cash_collected', 'Cash collected', 'money'],
  ['overdue_balance', 'Overdue balance', 'money', 'alert'],
  ['due_next_30_days', 'Due in the next 30 days', 'money'],
  ['available_units', 'Units available', 'count'],
  ['overdue_milestones', 'Overdue construction milestones', 'count', 'alert'],
]

/**
 * The tiles at the top of Home. Management roles get the six executive figures; other staff get
 * the counts their role can read from the dashboard summary.
 */
export function headlineTiles(data) {
  const executive = data?.executive?.available ? data.executive : null
  if (executive) {
    return HEADLINES.map(([key, label, kind, tone]) => {
      const m = executive.metrics?.[key]
      const available = m?.available === true
      return {
        key, label, kind,
        value: available ? m.value : null,
        note: available ? m.detail || '' : m?.reason || 'Not provided by the server.',
        path: available ? m.drilldown?.path ?? null : null,
        alert: tone === 'alert' && available && Number(m.value) > 0,
        target: available ? targetOf(m.target) : null,
      }
    })
  }
  const s = data?.summary ?? {}
  return [
    { key: 'units_available', label: 'Units available', kind: 'count', value: s.units_available ?? null, note: 'Current inventory' },
    { key: 'active_reservations', label: 'Active reservations', kind: 'count', value: s.active_reservations ?? null, note: 'Current' },
    { key: 'confirmed_contracts', label: 'Contracts confirmed', kind: 'count', value: s.confirmed_contracts ?? null, note: 'This month' },
    { key: 'agreed_contract_value', label: 'Agreed contract value', kind: 'money', value: s.agreed_contract_value ?? null, note: 'This month; commercial value, not revenue' },
    { key: 'new_leads', label: 'New leads', kind: 'count', value: s.new_leads ?? null, note: 'This month' },
  ].map((tile) => ({ ...tile, path: null, alert: false }))
}

/** The first `limit` recorded exceptions, oldest due date first, and how many there are. */
export function attention(data, limit = 5) {
  const decisions = data?.executive?.available ? data.executive.decisions : null
  if (!decisions?.available) return { available: false, total: 0, items: [] }
  const items = [...(decisions.items ?? [])].sort((a, b) => String(a.due_date ?? '9').localeCompare(String(b.due_date ?? '9')))
  // The server sends at most 10 items and its own total (null when a source is unreadable).
  const total = Number.isInteger(decisions.total) ? decisions.total : items.length
  return { available: true, total, snoozed: Number.isInteger(decisions.snoozed) ? decisions.snoozed : 0, items: items.slice(0, limit) }
}

/** Exposure counts worth flagging: available and above zero. */
export function exposureFlags(data) {
  const exposure = data?.executive?.available ? data.executive.exposure : null
  if (!exposure?.available) return []
  // "Inventory registration age" is a median of days, not a count of records: left out, as on Live.
  return (exposure.items ?? []).filter((item) => item.available === true && item.kind === 'count' && !/\bage\b/i.test(item.label) && Number(item.value) > 0)
}

/** The six-month trend, or an empty list when the server has none for this user. */
export function trend(data) {
  return data?.executive?.available && data.executive.trends?.available ? pairedMonths(data.executive.trends.months) : []
}

/** UX-12: who has an attention item: its assignees, else the recorded engineer, else nobody. */
export function ownerText(item) {
  const assigned = item?.assigned_names?.length ? item.assigned_names : item?.assigned_to ?? []
  if (assigned.length) return `Assigned to ${assigned.join(', ')}`
  const owner = item?.owner_name || item?.owner
  // A payment notice names its reporter (G50); construction items their engineer.
  return owner ? `${item?.owner_role || 'Engineer'} ${owner}` : 'No owner yet'
}

const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

/** UX-12: the dates Snooze accepts (tomorrow to 90 days ahead, as the server) and a default week. */
export function snoozeBounds(today) {
  const day = (n) => isoDay(new Date(today.getFullYear(), today.getMonth(), today.getDate() + n))
  return { min: day(1), week: day(7), max: day(90) }
}

const STATUS_TEXT = { green: 'On target', amber: 'Close', red: 'Off target' }

/** UX-10: a figure's target from the server ({ value, kind, status, draft }), or null. */
export function targetOf(target) {
  if (!target || !['green', 'amber', 'red'].includes(target.status)) return null
  return {
    value: target.value,
    prefix: target.kind === 'at_most' ? 'Limit' : 'Target',
    status: target.status,
    statusText: STATUS_TEXT[target.status],
    draft: target.draft !== false,
  }
}
