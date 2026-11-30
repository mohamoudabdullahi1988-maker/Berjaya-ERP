// The live top of Home (29 Nov 2026): figures come from the server answer only.
import test from 'node:test'
import assert from 'node:assert/strict'
import { attention, exposureFlags, greeting, headlineTiles, HEADLINES, trend } from '../src/home.js'

const metric = (value, extra = {}) => ({ available: true, value, detail: 'Synthetic records', drilldown: { path: '/app/query-report/x' }, ...extra })
const executive = {
  available: true,
  metrics: {
    sales_value: metric('12000.00'),
    cash_collected: metric('4000.00'),
    overdue_balance: metric('1500.00'),
    due_next_30_days: { available: false, value: null, reason: 'Your role cannot read payment schedules.' },
    available_units: metric(7),
    overdue_milestones: metric(0),
  },
  decisions: { available: true, items: [
    { id: 'b', title: 'Review overdue stage', reference: 'SCJ-2', due_date: '2026-11-20', drilldown: { path: '/berjaya/construction/SCJ-2' } },
    { id: 'a', title: 'Review expired reservation', reference: 'RES-1', due_date: '2026-11-02' },
    { id: 'c', title: 'Review draft contract', reference: 'SSC-9', due_date: '2026-11-25' },
  ] },
  exposure: { available: true, items: [
    { label: 'Active reservations past expiry', available: true, value: 3, kind: 'count' },
    { label: 'Overdue construction stages', available: true, value: 0, kind: 'count' },
    { label: 'Inventory registration age', available: true, value: 41, kind: 'count' },
    { label: 'Unread source', available: false, value: null, kind: 'count' },
  ] },
  trends: { available: true, months: [{ label: 'Oct 2026', sales_value: '2000.00', received: '500.00' }, { label: 'Nov 2026*', sales_value: '1000.00', received: null }] },
}

test('greeting follows the time of day and uses the first name only', () => {
  assert.equal(greeting(8, 'Amina Hassan Ali'), 'Good morning, Amina')
  assert.equal(greeting(14, 'Amina'), 'Good afternoon, Amina')
  assert.equal(greeting(20, '  Amina  '), 'Good evening, Amina')
  assert.equal(greeting(9, undefined), 'Good morning')
})

test('management roles get the six executive figures; a withheld one stays unavailable', () => {
  const tiles = headlineTiles({ executive })
  assert.deepEqual(tiles.map((t) => t.key), HEADLINES.map(([key]) => key))
  const due = tiles.find((t) => t.key === 'due_next_30_days')
  assert.equal(due.value, null) // never 0
  assert.match(due.note, /cannot read/)
  assert.equal(due.path, null)
  assert.equal(tiles.find((t) => t.key === 'overdue_balance').alert, true)
  assert.equal(tiles.find((t) => t.key === 'overdue_milestones').alert, false) // zero is not an alert
  assert.equal(tiles.find((t) => t.key === 'sales_value').path, '/app/query-report/x')
})

test('other staff get the summary counts their role can read', () => {
  const tiles = headlineTiles({ executive: { available: false }, summary: { units_available: 4, active_reservations: null } })
  assert.equal(tiles.find((t) => t.key === 'units_available').value, 4)
  assert.equal(tiles.find((t) => t.key === 'active_reservations').value, null)
  assert.ok(tiles.every((t) => t.alert === false && t.path === null))
})

test('needs attention lists the oldest due first, counts all and flags non-zero counts only', () => {
  const todo = attention({ executive }, 2)
  assert.equal(todo.total, 3)
  assert.deepEqual(todo.items.map((i) => i.id), ['a', 'b'])
  assert.deepEqual(exposureFlags({ executive }).map((f) => f.label), ['Active reservations past expiry'])
  assert.deepEqual(attention({ executive: { available: false } }), { available: false, total: 0, items: [] })
  assert.deepEqual(exposureFlags(null), [])
})

test('the six-month trend comes from the server months, on one scale', () => {
  const months = trend({ executive })
  assert.equal(months.length, 2)
  assert.equal(months[1].partial, true)
  assert.equal(months[0].receivedHeight, 25)
  assert.deepEqual(trend({ executive: { ...executive, trends: { available: false } } }), [])
})

test('the attention total is the server total, not the ten items it sends', () => {
  const items = Array.from({ length: 10 }, (_, i) => ({ id: `j${i}`, title: 'Review', due_date: `2026-10-${10 + i}` }))
  assert.equal(attention({ executive: { available: true, decisions: { available: true, total: 25, items } } }).total, 25)
  assert.equal(attention({ executive: { available: true, decisions: { available: true, total: null, items } } }).total, 10)
})

test('attention owner: assignees first, then the engineer, else nobody (UX-12)', async () => {
  const { ownerText, snoozeBounds } = await import('../src/home.js')
  assert.equal(ownerText({ assigned_to: ['a@x'], assigned_names: ['Amina Ali'], owner_name: 'Omar' }), 'Assigned to Amina Ali')
  assert.equal(ownerText({ assigned_to: ['a@x'], assigned_names: [] }), 'Assigned to a@x')
  assert.equal(ownerText({ assigned_to: [], owner: 'eng@x', owner_name: 'Omar Farah' }), 'Engineer Omar Farah')
  assert.equal(ownerText({ assigned_to: [] }), 'No owner yet')
  // Snooze dates: tomorrow to 90 days ahead, a week by default (the server checks the same).
  assert.deepEqual(snoozeBounds(new Date(2026, 10, 29)), { min: '2026-11-30', week: '2026-12-06', max: '2027-02-27' })
})

test('a figure shows its target and state, marked draft until Sidra confirms (UX-10)', async () => {
  const { targetOf } = await import('../src/home.js')
  const withTarget = { ...executive, metrics: { ...executive.metrics,
    sales_value: metric('12000.00', { target: { value: '150000.00', kind: 'at_least', status: 'red', draft: true } }),
    overdue_milestones: metric(0, { target: { value: 5, kind: 'at_most', status: 'green', draft: false } }) } }
  const tiles = headlineTiles({ executive: withTarget })
  assert.deepEqual(tiles.find((t) => t.key === 'sales_value').target,
    { value: '150000.00', prefix: 'Target', status: 'red', statusText: 'Off target', draft: true })
  const limit = tiles.find((t) => t.key === 'overdue_milestones').target
  assert.equal(limit.prefix, 'Limit')
  assert.equal(limit.draft, false)
  assert.equal(tiles.find((t) => t.key === 'cash_collected').target, null) // no target sent
  assert.equal(tiles.find((t) => t.key === 'due_next_30_days').target, null) // unavailable figure
  assert.equal(targetOf({ value: 1, kind: 'at_least', status: 'purple' }), null)
})

test('a payment notice names its reporter, not an engineer', async () => {
  const { ownerText } = await import('../src/home.js')
  assert.equal(ownerText({ owner: 'sales@example.com', owner_name: 'Sales Person', owner_role: 'Reported by' }), 'Reported by Sales Person')
  assert.equal(ownerText({ owner: 'eng@example.com', owner_name: 'Eng' }), 'Engineer Eng')
})
