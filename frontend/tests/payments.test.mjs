import test from 'node:test'
import assert from 'node:assert/strict'

import {
  actionMap,
  agreementLine,
  amountError,
  draftUrl,
  evidenceError,
  findAgreements,
  getNotices,
  groupTitle,
  isBatchMethod,
  newPaymentRoute,
  noticeLine,
  queueItems,
  receiptMessage,
  receiptUrl,
  receivedOnError,
  reportArgs,
  reportErrors,
  reportPayment,
  shortMoney,
  toCents,
  todayIn,
  uploadEvidence,
  visibleTabs,
  waitingText,
  whatsappReceiptUrl,
} from '../src/payments.js'

// Synthetic records only.
const ROW = {
  name: 'SPN-2026-00001',
  unit_label: 'Plot H-112',
  agreement: 'SSC-2026-00007',
  customer_name: 'Synthetic Buyer',
  amount: '250.00',
  currency: 'USD',
  mode_of_payment: 'ZAAD',
  received_on: '2026-11-29',
  status: 'Reported',
}

test('a notice reads as one line with the plot beside the contract', () => {
  assert.equal(noticeLine(ROW), 'Plot H-112 · SSC-2026-00007 · Synthetic Buyer · USD 250 · ZAAD · 29 Nov · Reported')
  assert.equal(noticeLine({ ...ROW, amount: null, unit_label: '' }), 'SSC-2026-00007 · Synthetic Buyer · Unavailable · ZAAD · 29 Nov · Reported')
  assert.equal(agreementLine(ROW), 'Plot H-112 · SSC-2026-00007')
  assert.equal(shortMoney('250.50', 'USD'), 'USD 250.50')
})

test('waiting badge text', () => {
  assert.equal(waitingText(2), 'Waiting 2 business days')
  assert.equal(waitingText(1), 'Waiting 1 business day')
  assert.equal(waitingText(0), '')
  assert.equal(waitingText(null), '')
})

test('tabs follow the create permission and the scopes the server refused', () => {
  assert.deepEqual(visibleTabs({ canReport: true, denied: ['queue'] }).map((t) => t.key), ['mine', 'all'])
  assert.deepEqual(visibleTabs({ canReport: false }).map((t) => t.key), ['queue', 'all'])
  assert.deepEqual(visibleTabs({ canReport: null }).map((t) => t.key), ['mine', 'queue', 'all'])
})

test('ZAAD and eDahab are batch methods; Bank and Cash are not', () => {
  assert.ok(isBatchMethod('ZAAD'))
  assert.ok(isBatchMethod('eDahab'))
  assert.ok(isBatchMethod('E-Dahab'))
  assert.ok(!isBatchMethod('Bank'))
  assert.ok(!isBatchMethod('Cash'))
})

test('queue keeps server order and puts each batch at its oldest notice', () => {
  const rows = [
    { ...ROW, name: 'A', mode_of_payment: 'Bank', received_on: '2026-11-25' },
    { ...ROW, name: 'B', mode_of_payment: 'ZAAD', received_on: '2026-11-26', needs_attention: true },
    { ...ROW, name: 'C', mode_of_payment: 'Cash', received_on: '2026-11-27' },
    { ...ROW, name: 'D', mode_of_payment: 'ZAAD', received_on: '2026-11-26' },
  ]
  const groups = [{ mode_of_payment: 'ZAAD', day: '2026-11-26', count: 2, total: '500.00', names: ['B', 'D'] }]
  const items = queueItems(rows, groups)
  assert.deepEqual(items.map((item) => item.key), ['A', 'ZAAD|2026-11-26', 'C'])
  const batch = items[1]
  assert.equal(batch.kind, 'group')
  assert.deepEqual(batch.rows.map((row) => row.name), ['B', 'D'])
  assert.equal(batch.needs_attention, true)
  assert.equal(batch.currency, 'USD')
  assert.equal(groupTitle(batch), 'ZAAD · 26 Nov · 2 payments · USD 500')
  assert.deepEqual(queueItems([], undefined), [])
})

test('amounts: more than zero and not above the term outstanding', () => {
  assert.equal(toCents('250.5'), 25050)
  assert.equal(toCents('1,000'), 100000)
  assert.equal(toCents(0.1 + 0.2), 30)
  assert.equal(toCents('2.505'), null)
  assert.equal(toCents('-5'), null)
  assert.equal(amountError('', '300.00', 'USD'), 'Enter the amount the customer paid.')
  assert.equal(amountError('abc', '300.00', 'USD'), 'Enter the amount as a number, for example 250 or 250.50.')
  assert.equal(amountError('0', '300.00', 'USD'), 'The amount must be more than zero.')
  assert.equal(amountError('300.01', '300.00', 'USD'), 'The amount is more than this term still owes (USD 300.00).')
  assert.equal(amountError('300', '300.00', 'USD'), '')
  assert.equal(amountError('300', 300, 'USD'), '')
  assert.equal(amountError('120.25', '300.00', 'USD'), '')
})

test('date received: required and not in the future, in Somaliland time', () => {
  // 21:30 UTC on 29 Nov is already 30 Nov in Mogadishu (UTC+3).
  assert.equal(todayIn(new Date('2026-11-29T21:30:00Z')), '2026-11-30')
  assert.equal(todayIn(new Date('2026-11-29T10:00:00Z')), '2026-11-29')
  assert.equal(receivedOnError('2026-11-30', '2026-11-29'), 'The date received cannot be in the future.')
  assert.equal(receivedOnError('2026-11-29', '2026-11-29'), '')
  assert.equal(receivedOnError('', '2026-11-29'), 'Enter the date the money was received.')
})

test('evidence is a photo, screenshot or PDF', () => {
  assert.equal(evidenceError(null), 'Add a photo, screenshot or PDF of the payment.')
  assert.equal(evidenceError(null, { required: false }), '')
  assert.equal(evidenceError({ name: 'slip.jpg', type: 'image/jpeg' }), '')
  assert.equal(evidenceError({ name: 'slip.pdf', type: 'application/pdf' }), '')
  assert.equal(evidenceError({ name: 'slip.heic', type: '' }), '')
  assert.equal(evidenceError({ name: 'slip.docx', type: 'application/msword' }), 'The evidence must be a photo, a screenshot or a PDF.')
})

test('report form errors and the exact report_payment arguments', () => {
  const term = { sales_invoice: 'SINV-SYN-1', payment_term: 'Installment 2', due_date: '2026-11-15', outstanding: '300.00' }
  const form = { amount: '250', mode_of_payment: 'ZAAD', payer_reference: ' TX-1 ', received_on: '2026-11-29', evidence: { name: 'a.png', type: 'image/png' } }
  assert.deepEqual(reportErrors(form, term, { today: '2026-11-29' }), {})
  assert.deepEqual(Object.keys(reportErrors({}, null, { today: '2026-11-29' })).sort(), ['amount', 'evidence', 'mode_of_payment', 'received_on', 'term'])
  assert.deepEqual(reportArgs({ agreement_doctype: 'Sidra Sale Contract', agreement: 'SSC-2026-00007' }, term, form), {
    agreement_doctype: 'Sidra Sale Contract',
    agreement: 'SSC-2026-00007',
    sales_invoice: 'SINV-SYN-1',
    payment_term: 'Installment 2',
    amount: '250',
    mode_of_payment: 'ZAAD',
    payer_reference: 'TX-1',
    received_on: '2026-11-29',
  })
})

test('calls use the contract method names', async () => {
  const seen = []
  const fake = {
    apiGet: async (path, params) => (seen.push(['GET', path, params]), { message: { rows: [] } }),
    apiPost: async (method, args) => (seen.push(['POST', method, args]), { name: 'SPN-1' }),
    apiUpload: async (file, args) => (seen.push(['UPLOAD', file.name, args]), {}),
  }
  assert.deepEqual(await findAgreements('H-112', fake), { rows: [] })
  await getNotices('queue', {}, fake)
  await reportPayment({ amount: '1' }, fake)
  await uploadEvidence('SPN-1', { name: 'a.png' }, fake)
  assert.deepEqual(seen, [
    ['GET', '/api/method/sidra_realestate.api.payment_notices.find_agreements', { query: 'H-112' }],
    ['GET', '/api/method/sidra_realestate.api.payment_notices.get_notices', { scope: 'queue', company: undefined, status: undefined }],
    ['POST', 'sidra_realestate.api.payment_notices.report_payment', { amount: '1' }],
    ['UPLOAD', 'a.png', { doctype: 'Sidra Payment Notice', docname: 'SPN-1', fieldname: 'evidence', isPrivate: true }],
  ])
  assert.equal(receiptUrl('SPN 1'), '/api/method/sidra_realestate.api.payment_notices.download_receipt?name=SPN%201')
})

test('routes', () => {
  assert.deepEqual(newPaymentRoute(null), { name: 'payment-new' })
  assert.deepEqual(newPaymentRoute({ agreement_doctype: 'Sidra Sale Contract', agreement: 'SSC-1' }), {
    name: 'payment-new',
    query: { agreement_doctype: 'Sidra Sale Contract', agreement: 'SSC-1' },
  })
})

test('actions accept keys or objects and keep their extra facts', () => {
  const map = actionMap(['edit', { action: 'open_draft', desk_url: '/app/payment-entry/ACC-PAY-SYN-1' }, null])
  assert.deepEqual(Object.keys(map), ['edit', 'open_draft'])
  assert.equal(draftUrl(map.open_draft, {}), '/app/payment-entry/ACC-PAY-SYN-1')
  assert.equal(draftUrl({ desk_url: 'https://elsewhere.example/x' }, {}), null)
})

test('WhatsApp receipt: confirmed only, international numbers only, no invented wording', () => {
  const notice = { ...ROW, status: 'Confirmed', payment_entry: 'ACC-PAY-SYN-0001', company: 'Synthetic Homes' }
  assert.equal(
    receiptMessage(notice),
    'Synthetic Homes\nPayment received: USD 250.00 for SSC-2026-00007 (Plot H-112).\nReceipt number: ACC-PAY-SYN-0001\nThank you.',
  )
  const url = whatsappReceiptUrl('+252 63 000 0000', notice)
  assert.ok(url.startsWith('https://wa.me/252630000000?text='))
  assert.equal(decodeURIComponent(url.split('text=')[1]), receiptMessage(notice))
  assert.equal(whatsappReceiptUrl('063 000 0000', notice), null) // local form: no guess
  assert.equal(whatsappReceiptUrl('+252630000000', { ...notice, status: 'Reported' }), null)
  assert.equal(whatsappReceiptUrl(null, notice), null)
  assert.ok(!receiptMessage({ ...notice, company: '' }).includes('Sidra'))
})
