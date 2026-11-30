// Payment notices (decision G50, docs/PAYMENT-CAPTURE_v0.2.md): Sales reports what a customer
// says they paid, Finance confirms it with an ERPNext Payment Entry it submits itself. This module
// holds the calls and the pure display rules; it posts nothing to the ledger and adds nothing up
// except to check a typed amount against the term outstanding the server sent.

import { apiGet, apiPost, apiUpload } from './api.js'
import { contactLinks } from './channels.js'
import { isAmount, money, sitePath } from './format.js'

export const NOTICE_DOCTYPE = 'Sidra Payment Notice'
const API = 'sidra_realestate.api.payment_notices.'
export const EVIDENCE_ACCEPT = 'image/*,application/pdf'
export const TIME_ZONE = 'Africa/Mogadishu'

// ---------------------------------------------------------------- server calls

const client = { apiGet, apiPost, apiUpload }
const get = async (method, params, api = client) => (await api.apiGet('/api/method/' + API + method, params)).message

export const findAgreements = (query, api) => get('find_agreements', { query }, api)
export const getPayableTerms = (agreement_doctype, agreement, api) => get('get_payable_terms', { agreement_doctype, agreement }, api)
export const getNotices = (scope, { company, status } = {}, api) => get('get_notices', { scope, company, status }, api)
export const getNotice = (name, api) => get('get_notice', { name }, api)

/** Create the notice (Sales). Returns `{name}`; it is not in the Finance queue until submitReport. */
export const reportPayment = (args, api = client) => api.apiPost(API + 'report_payment', args)
export const submitReport = (name, api = client) => api.apiPost(API + 'submit_report', { name })
export const prepareDraftPayment = (name, api = client) => api.apiPost(API + 'prepare_draft_payment', { name })
export const returnNotice = (name, reason, api = client) => api.apiPost(API + 'return_notice', { name, reason })

/** Change a Reported or Returned notice (Sales). Frappe's own set_value saves it under the user's
 * permissions; the notice's server rules refuse a change once it is Confirmed. */
export const updateNotice = (name, values, api = client) =>
  api.apiPost('frappe.client.set_value', { doctype: NOTICE_DOCTYPE, name, fieldname: values })

/** The evidence goes to the notice's private `evidence` field through Frappe's upload. */
export const uploadEvidence = (name, file, api = client) =>
  api.apiUpload(file, { doctype: NOTICE_DOCTYPE, docname: name, fieldname: 'evidence', isPrivate: true })

/** The receipt PDF (ERPNext's standard Payment Entry print format), opened by the browser. */
export const receiptUrl = (name) => `/api/method/${API}download_receipt?name=${encodeURIComponent(name)}`

// ---------------------------------------------------------------- routes

export const paymentsRoute = (tab) => ({ name: 'payments', ...(tab ? { query: { tab } } : {}) })
export const paymentRoute = (name) => ({ name: 'payment-detail', params: { name } })
export function newPaymentRoute(agreement) {
  if (!agreement?.agreement_doctype || !agreement?.agreement) return { name: 'payment-new' }
  return { name: 'payment-new', query: { agreement_doctype: agreement.agreement_doctype, agreement: agreement.agreement } }
}
export const editPaymentRoute = (name) => ({ name: 'payment-new', query: { edit: name } })

/** The agreement's own page in Berjaya. */
export function agreementRoute(row) {
  if (!row?.agreement) return null
  if (row.agreement_doctype === 'Sidra Sale Contract') return { name: 'contract-detail', params: { name: row.agreement } }
  if (row.agreement_doctype === 'Sidra Construction Job') return { name: 'construction-detail', params: { name: row.agreement } }
  return null
}

// ---------------------------------------------------------------- labels

export const STATUS = {
  Reported: { text: 'Reported', tone: 'current', help: 'Waiting for Finance to confirm it.' },
  Confirmed: { text: 'Confirmed', tone: 'completed', help: 'Finance has submitted the payment in ERPNext.' },
  Returned: { text: 'Returned', tone: 'blocked', help: 'Finance sent it back. Check the reason, correct it and send it again.' },
}
export const statusOf = (status) => STATUS[status] ?? { text: status || 'Draft', tone: 'muted', help: 'Not sent to Finance yet.' }

export const TABS = [
  { key: 'mine', label: 'My payments', empty: 'You have not reported a payment yet.' },
  { key: 'queue', label: 'Finance queue', empty: 'No payment is waiting for Finance.' },
  { key: 'all', label: 'All', empty: 'No payment notice is visible to your account.' },
]

/**
 * The tabs this user may use. `canReport` is the server's create permission for notices when the
 * boot data carries it (null when it does not); `denied` holds the scopes the server refused.
 * The server checks every scope again; this only hides tabs that would show a refusal.
 */
export function visibleTabs({ canReport = null, denied = [] } = {}) {
  return TABS.filter((tab) => !denied.includes(tab.key) && !(tab.key === 'mine' && canReport === false))
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
/** "29 Nov" from a server date. */
export function shortDate(value) {
  const match = typeof value === 'string' && /^(\d{4})-(\d{2})-(\d{2})/.exec(value)
  return match ? `${Number(match[3])} ${MONTHS[Number(match[2]) - 1]}` : '—'
}

/** "USD 250" for whole amounts, "USD 250.50" otherwise; "Unavailable" when withheld. */
export function shortMoney(value, currency) {
  const text = money(value, currency)
  return text.endsWith('.00') ? text.slice(0, -3) : text
}

export function waitingText(days) {
  if (typeof days !== 'number' || !Number.isFinite(days) || days < 1) return ''
  return `Waiting ${days} business ${days === 1 ? 'day' : 'days'}`
}

/** "Plot H-112 · SSC-… · Buyer · USD 250 · ZAAD · 29 Nov · Reported": one notice in one line. */
export function noticeLine(row = {}, { status = true } = {}) {
  return [
    row.unit_label,
    row.agreement,
    row.customer_name || row.customer,
    shortMoney(row.amount, row.currency),
    row.mode_of_payment,
    shortDate(row.received_on),
    status ? statusOf(row.status).text : '',
  ]
    .filter((part) => part && part !== '—')
    .join(' · ')
}

/** The plot/house beside the contract or job number, the reference Sales and Finance share. */
export function agreementLine(row = {}) {
  return [row.unit_label, row.agreement].filter(Boolean).join(' · ')
}

// ---------------------------------------------------------------- Finance queue

/** ZAAD and eDahab are reconciled in daily batches; Bank and Cash one by one. */
export const isBatchMethod = (mode) => /^(zaad|e-?dahab)\b/i.test(String(mode || '').trim())

/**
 * The queue in the order Finance works it: the server's rows (oldest first) with each ZAAD/eDahab
 * day batch in the place of its oldest notice. A row the server grouped appears once, in its group.
 */
export function queueItems(rows = [], groups = []) {
  const byName = new Map(rows.map((row) => [row.name, row]))
  const groupOf = new Map()
  const items = []
  const placed = new Set()
  for (const group of groups ?? []) {
    for (const name of group.names ?? []) groupOf.set(name, group)
  }
  for (const row of rows) {
    const group = groupOf.get(row.name)
    if (!group) {
      items.push({ kind: 'notice', key: row.name, row })
      continue
    }
    if (placed.has(group)) continue
    placed.add(group)
    const members = (group.names ?? []).map((name) => byName.get(name)).filter(Boolean)
    items.push({
      kind: 'group',
      key: `${group.mode_of_payment}|${group.day}`,
      mode_of_payment: group.mode_of_payment,
      day: group.day,
      count: group.count ?? members.length,
      total: group.total,
      currency: group.currency ?? members[0]?.currency ?? null,
      needs_attention: members.some((member) => member.needs_attention),
      rows: members,
    })
  }
  return items
}

export function groupTitle(item) {
  const count = item.count === 1 ? '1 payment' : `${item.count} payments`
  return `${item.mode_of_payment} · ${shortDate(item.day)} · ${count} · ${shortMoney(item.total, item.currency)}`
}

// ---------------------------------------------------------------- the report form

/** Whole cents from a typed amount or a server amount; null when it is not a plain number. */
export function toCents(value) {
  const text = typeof value === 'number' ? (Number.isFinite(value) ? value.toFixed(2) : '') : String(value ?? '').trim().replace(/,/g, '')
  const match = /^(\d+)(?:\.(\d{0,2}))?$/.exec(text)
  if (!match) return null
  return Number(match[1]) * 100 + Number((match[2] ?? '').padEnd(2, '0'))
}

/** The plain reason a typed amount cannot be sent, or '' when it can. */
export function amountError(value, outstanding, currency) {
  if (String(value ?? '').trim() === '') return 'Enter the amount the customer paid.'
  const cents = toCents(value)
  if (cents === null) return 'Enter the amount as a number, for example 250 or 250.50.'
  if (cents <= 0) return 'The amount must be more than zero.'
  const limit = isAmount(outstanding) && Number(outstanding) >= 0 ? toCents(outstanding) : null
  if (limit !== null && cents > limit) return `The amount is more than this term still owes (${money(outstanding, currency)}).`
  return ''
}

/** Today's date in Somaliland, "YYYY-MM-DD". */
export function todayIn(now = new Date(), timeZone = TIME_ZONE) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' })
      .formatToParts(now)
      .map((part) => [part.type, part.value]),
  )
  return `${parts.year}-${parts.month}-${parts.day}`
}

export function receivedOnError(value, today) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(value || ''))) return 'Enter the date the money was received.'
  if (value > today) return 'The date received cannot be in the future.'
  return ''
}

export function evidenceError(file, { required = true } = {}) {
  if (!file) return required ? 'Add a photo, screenshot or PDF of the payment.' : ''
  const type = String(file.type || '')
  const name = String(file.name || '').toLowerCase()
  if (type.startsWith('image/') || type === 'application/pdf' || /\.(pdf|jpe?g|png|webp|heic|heif)$/.test(name)) return ''
  return 'The evidence must be a photo, a screenshot or a PDF.'
}

/** Every reason the form cannot be sent yet, by field; empty when it can. */
export function reportErrors(form, term, { today, evidenceRequired = true } = {}) {
  const errors = {}
  if (!term) errors.term = 'Choose the installment the customer is paying.'
  const amount = amountError(form.amount, term?.outstanding, form.currency)
  if (amount) errors.amount = amount
  if (!form.mode_of_payment) errors.mode_of_payment = 'Choose how the customer paid.'
  const received = receivedOnError(form.received_on, today)
  if (received) errors.received_on = received
  const evidence = evidenceError(form.evidence, { required: evidenceRequired })
  if (evidence) errors.evidence = evidence
  return errors
}

/** The arguments of report_payment, exactly as the contract names them. */
export function reportArgs(agreement, term, form) {
  return {
    agreement_doctype: agreement.agreement_doctype,
    agreement: agreement.agreement,
    sales_invoice: term.sales_invoice,
    payment_term: term.payment_term,
    amount: String(form.amount).trim().replace(/,/g, ''),
    mode_of_payment: form.mode_of_payment,
    payer_reference: String(form.payer_reference || '').trim(),
    received_on: form.received_on,
  }
}

/** A payable term's identity, so a choice survives a reload of the list. */
export const termKey = (term) => (term ? `${term.sales_invoice}|${term.payment_term}` : '')

export const METHODS = ['Cash', 'Bank', 'ZAAD', 'eDahab']

// ---------------------------------------------------------------- the notice's actions

/**
 * The actions the server offers on a notice, by key. The server sends each as a key or as
 * `{action|key, ...extra}`; extra facts (desk_url, phone) stay with their action.
 */
export function actionMap(actions = []) {
  const map = {}
  for (const entry of actions ?? []) {
    if (typeof entry === 'string') map[entry] = { key: entry }
    else if (entry && typeof entry === 'object') {
      const key = entry.action ?? entry.key ?? entry.name
      if (key) map[key] = { ...entry, key }
    }
  }
  return map
}

/** The draft Payment Entry's Desk page, only when it is a path on this site. */
export const draftUrl = (action, notice) => sitePath(action?.desk_url ?? notice?.desk_url ?? null)

/** The customer's number for WhatsApp as the server gave it with the `whatsapp` action. */
export function whatsappPhone(action, notice) {
  return action?.phone ?? action?.whatsapp_no ?? action?.mobile_no ?? notice?.customer_phone ?? notice?.whatsapp_no ?? null
}

/** WhatsApp receipt text. English only; the Company name is the record's, nothing is invented. */
export function receiptMessage(notice = {}) {
  const lines = []
  if (notice.company) lines.push(notice.company)
  const reference = [notice.agreement, notice.unit_label].filter(Boolean)
  const against = reference.length ? ` for ${reference[0]}${reference[1] ? ` (${reference[1]})` : ''}` : ''
  lines.push(`Payment received: ${money(notice.amount, notice.currency)}${against}.`)
  if (notice.payment_entry) lines.push(`Receipt number: ${notice.payment_entry}`)
  lines.push('Thank you.')
  return lines.join('\n')
}

/**
 * The click-to-chat link for a confirmed notice, or null. The number must be in international
 * form (channels.js decides); a number that cannot be read confidently gets no link.
 */
export function whatsappReceiptUrl(phone, notice) {
  if (notice?.status !== 'Confirmed' || !notice?.payment_entry) return null
  const link = contactLinks({ mobile_no: phone }).find((entry) => entry.label === 'WhatsApp')
  return link ? `${link.href}?text=${encodeURIComponent(receiptMessage(notice))}` : null
}

/** The timeline's words for each event. */
export const EVENT_TEXT = {
  Reported: 'Reported by Sales',
  'Draft prepared': 'Draft payment prepared in ERPNext',
  Confirmed: 'Confirmed by Finance',
  Returned: 'Returned by Finance',
  'Re-reported': 'Sent to Finance again',
  'Entry cancelled': 'Payment cancelled in ERPNext',
}
