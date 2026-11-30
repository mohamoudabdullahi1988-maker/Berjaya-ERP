import test from 'node:test'
import assert from 'node:assert/strict'

import { TEMPLATES, WINDOWS, groupByDate, reminderText, rowLine, rowLinks, shortDate, unitText } from '../src/due-today.js'

const row = (values = {}) => ({
  id: 'ROW-1',
  contract_id: 'SSC-2026-00001',
  customer: '_Test Buyer',
  customer_display: 'Test Buyer',
  units: [{ unit: 'H-112', unit_type: 'Plot' }],
  due_date: '2026-11-29',
  date_state: 'today',
  amount: '250.00',
  currency: 'USD',
  contact: { available: true, mobile_no: '+252 63 000 0199', phone: null },
  ...values,
})

test('the three windows are offered in order', () => {
  assert.deepEqual(WINDOWS.map((w) => w.key), ['today', 'overdue_7', 'next_7'])
})

test('a row reads plot, contract, buyer, amount and date', () => {
  assert.equal(rowLine(row()), 'Plot H-112 · SSC-2026-00001 · Test Buyer · USD 250.00 due 29 Nov')
  assert.equal(rowLine(row({ units: [], amount: null })), 'SSC-2026-00001 · Test Buyer · amount unavailable due 29 Nov')
  assert.equal(unitText(row({ units: [{ unit: 'H-1', unit_type: 'Plot' }, { unit: 'B-4', unit_type: null }] })), 'Plot H-1, Unit B-4')
  assert.equal(shortDate('2026-01-05'), '5 Jan')
  assert.equal(shortDate(null), '—')
})

test('international numbers get call and WhatsApp links with the reminder filled in', () => {
  const links = rowLinks(row(), 'Sidra Homes')
  assert.equal(links.call, 'tel:+252630000199')
  assert.ok(links.whatsapp.startsWith('https://wa.me/252630000199?text='))
  const text = decodeURIComponent(links.whatsapp.split('?text=')[1])
  assert.equal(text, reminderText(row(), 'Sidra Homes'))
  assert.match(text, /Sidra Homes/)
  assert.match(text, /USD 250\.00/)
  assert.match(text, /Plot H-112/)
  assert.match(text, /due today, 29 Nov/)
})

test('00 prefix is accepted as international', () => {
  assert.ok(rowLinks(row({ contact: { available: true, mobile_no: '00252 63 000 0199' } })).whatsapp.startsWith('https://wa.me/252630000199?'))
})

test('no WhatsApp button when the number is local, unclear, withheld or unsubscribed', () => {
  const local = rowLinks(row({ contact: { available: true, mobile_no: '063 000 0199' } }))
  assert.equal(local.whatsapp, null)
  assert.equal(local.call, null) // a leading zero is not a confident number either
  const shortLocal = rowLinks(row({ contact: { available: true, mobile_no: '630000199' } }))
  assert.equal(shortLocal.whatsapp, null)
  assert.equal(shortLocal.call, 'tel:630000199')
  for (const contact of [
    { available: true, mobile_no: 'call reception' },
    { available: true, mobile_no: null, phone: null },
    { available: false, reason: 'Your role cannot read this customer\'s contact.' },
    { available: true, mobile_no: '+252630000199', unsubscribed: true },
    undefined,
  ]) {
    assert.deepEqual(rowLinks(row({ contact })), { call: null, whatsapp: null }, JSON.stringify(contact))
  }
})

test('reminder wording never claims the amount is unpaid', () => {
  for (const state of ['past_due', 'today', 'upcoming']) {
    const text = reminderText(row({ date_state: state }), 'Sidra Homes')
    assert.doesNotMatch(text, /unpaid|overdue|late|penalt/i)
    assert.doesNotMatch(text, /\{\w+\}/)
  }
  assert.match(reminderText(row({ date_state: 'past_due' })), /was scheduled for 29 Nov/)
  assert.match(reminderText(row({ amount: null, units: [] })), /the agreed amount for your property/)
})

test('only English wording exists until Sidra supplies Somali; unknown languages fall back', () => {
  assert.deepEqual(Object.keys(TEMPLATES), ['en'])
  assert.equal(reminderText(row(), 'Sidra Homes', 'so'), reminderText(row(), 'Sidra Homes', 'en'))
})

test('rows group by due date in date order, keeping server order within a date', () => {
  const groups = groupByDate([
    row({ id: 'b', due_date: '2026-11-30' }),
    row({ id: 'a', due_date: '2026-11-29' }),
    row({ id: 'c', due_date: '2026-11-30' }),
  ])
  assert.deepEqual(groups.map((g) => [g.date, g.rows.map((r) => r.id)]), [
    ['2026-11-29', ['a']],
    ['2026-11-30', ['b', 'c']],
  ])
  assert.deepEqual(groupByDate(null), [])
})
