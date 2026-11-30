import test from 'node:test'
import assert from 'node:assert/strict'

import { contactLinks, dialNumber, whatsappDigits } from '../src/channels.js'
import { agreementTitle, contactWhatsapp, whatsappLink, whatsappMessage } from '../src/customer-card.js'

// Synthetic numbers and names only.
const sale = {
  kind: 'sale',
  name: 'SSC-2026-00057',
  type: 'Installment',
  status: 'Confirmed',
  company: 'Sidra Homes',
  unit_label: 'Plot H-112',
  currency: 'USD',
  balance: { amount: '4500.00', currency: 'USD' },
  next_due: { due_date: '2026-12-05', amount: '500.00', row_type: 'Installment' },
}

test('the unit number sits beside the agreement number', () => {
  assert.equal(agreementTitle(sale), 'Plot H-112 · SSC-2026-00057 · Installment · Confirmed')
  assert.equal(
    agreementTitle({ kind: 'construction', name: 'SCJ-2026-00003', type: 'Full Construction', status: 'In Progress', unit_label: 'Plot 7' }),
    'Plot 7 · SCJ-2026-00003 · Construction · In Progress',
  )
  assert.equal(agreementTitle({ name: 'SSC-2026-00001', status: 'Draft', unit_label: null }), 'SSC-2026-00001 · Draft')
})

test('only international numbers become WhatsApp digits; local numbers are not guessed', () => {
  assert.equal(whatsappDigits('+252 63 000 0123'), '252630000123')
  assert.equal(whatsappDigits('00252-63-000-0123'), '252630000123')
  assert.equal(whatsappDigits('(+252) 63.000.0123'), '252630000123')
  for (const local of ['063 000 0123', '630000123', '', null, undefined, '+0123456789', '+25263', 'abc']) {
    assert.equal(whatsappDigits(local), null, String(local))
  }
  assert.equal(dialNumber('063 000 0123'), null) // leading 0 is not a dialable international or local form here
  assert.equal(dialNumber('630000123'), '630000123')
})

test('contact links keep their behaviour after the shared normaliser', () => {
  assert.deepEqual(contactLinks({ mobile_no: '+252 63 000 0123' }).map((l) => l.href), ['tel:+252630000123', 'https://wa.me/252630000123'])
  assert.deepEqual(contactLinks({ mobile_no: '630000123' }).map((l) => l.label), ['Call'])
  assert.deepEqual(contactLinks({ mobile_no: '+252630000123', unsubscribed: 1 }), [])
})

test('the card contact gives WhatsApp only when allowed and international', () => {
  assert.equal(contactWhatsapp({ mobile_no: '+252630000123' }), '252630000123')
  assert.equal(contactWhatsapp({ mobile_no: '630000123', phone: '+252 63 000 0124' }), '252630000124')
  assert.equal(contactWhatsapp({ mobile_no: '+252630000123', unsubscribed: true }), null)
  assert.equal(contactWhatsapp({ mobile_no: '630000123' }), null)
  assert.equal(contactWhatsapp(null), null)
})

test('the message names balance and next due when they are available', () => {
  const text = whatsappMessage({ customerName: '_Test Buyer Amina', agreement: sale })
  assert.equal(
    text,
    [
      'Hello _Test Buyer Amina. This is Sidra Homes about Plot H-112 (SSC-2026-00057).',
      'Remaining balance: USD 4,500.00.',
      'Next payment: USD 500.00 due on 5 Dec 2026.',
      'Thank you.',
    ].join('\n'),
  )
})

test('missing figures are left out of the message, never "Unavailable" or zero', () => {
  const text = whatsappMessage({ customerName: 'Hodan', agreement: { ...sale, balance: null, next_due: null } })
  assert.doesNotMatch(text, /Unavailable|balance|0\.00/)
  assert.equal(text, 'Hello Hodan. This is Sidra Homes about Plot H-112 (SSC-2026-00057).\nThank you.')
  const withBadAmount = whatsappMessage({ agreement: { ...sale, balance: { amount: null, currency: 'USD' } } })
  assert.doesNotMatch(withBadAmount, /balance/)
})

test('a construction message gives recorded progress and stage', () => {
  const text = whatsappMessage({
    customerName: 'Amina',
    agreement: {
      kind: 'construction', name: 'SCJ-2026-00003', company: 'Sidra Homes', unit_label: 'Plot 7', currency: 'USD',
      balance: null, next_due: null,
      construction: { available: true, progress: 70, current_stage: 'Structure' },
    },
  })
  assert.match(text, /House progress: 70%, current stage Structure\./)
  const unknown = whatsappMessage({ agreement: { construction: { available: false, progress: null } } })
  assert.doesNotMatch(unknown, /progress/)
})

test('the click-to-chat link carries the encoded text, or nothing without a number', () => {
  assert.equal(whatsappLink('252630000123', 'Hi & bye\nok'), 'https://wa.me/252630000123?text=Hi%20%26%20bye%0Aok')
  assert.equal(whatsappLink('252630000123', ''), 'https://wa.me/252630000123')
  assert.equal(whatsappLink(null, 'x'), null)
  assert.equal(whatsappLink('+252630000123', 'x'), null)
})
