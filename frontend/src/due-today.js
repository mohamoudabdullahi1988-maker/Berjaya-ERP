// Due today: row text, phone and WhatsApp links, and the reminder wording. Nothing here sends
// a message; the WhatsApp link only opens a chat with the text filled in for staff to send.

import { contactLinks } from './channels.js'
import { money } from './format.js'

export const WINDOWS = [
  { key: 'today', label: 'Today' },
  { key: 'overdue_7', label: 'Last 7 days' },
  { key: 'next_7', label: 'Next 7 days' },
]

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** "29 Nov" from "2026-11-29". */
export function shortDate(value) {
  const match = typeof value === 'string' && /^(\d{4})-(\d{2})-(\d{2})/.exec(value)
  return match ? `${Number(match[3])} ${MONTHS[Number(match[2]) - 1]}` : '—'
}

/** "Plot H-112", "Plot H-112, House B-4", or "" when the contract lists no unit. */
export function unitText(row) {
  return (row?.units || [])
    .filter((unit) => unit?.unit)
    .map((unit) => `${unit.unit_type || 'Unit'} ${unit.unit}`)
    .join(', ')
}

/** "Plot H-112 · SSC-2026-00001 · Amina · USD 250.00 due 29 Nov". */
export function rowLine(row) {
  const amount = row.amount == null ? 'amount unavailable' : money(row.amount, row.currency)
  return [unitText(row), row.contract_id, row.customer_display || row.customer, `${amount} due ${shortDate(row.due_date)}`]
    .filter(Boolean)
    .join(' · ')
}

// Reminder wording, one place per language. Only English is written for now: Somali text is
// added here once Sidra supplies it (it is not invented). Placeholders: {name} {company}
// {amount} {units} {contract} {date}. The text never says the amount is unpaid.
export const TEMPLATES = {
  en: {
    past_due: 'Hello {name}, this is a reminder from {company} that the installment of {amount} for {units} (contract {contract}) was scheduled for {date}. If you have already paid, thank you, and please ignore this message.',
    today: 'Hello {name}, this is a reminder from {company} that the installment of {amount} for {units} (contract {contract}) is due today, {date}. If you have already paid, thank you, and please ignore this message.',
    upcoming: 'Hello {name}, this is a reminder from {company} that the installment of {amount} for {units} (contract {contract}) is due on {date}. Thank you.',
  },
  // so: { past_due: '…', today: '…', upcoming: '…' }  ← wording from Sidra, when supplied
}
export const DEFAULT_LANGUAGE = 'en'

/** The reminder text for one row; `company` is the business name (Sidra), from the server. */
export function reminderText(row, company, language = DEFAULT_LANGUAGE) {
  const set = TEMPLATES[language] || TEMPLATES[DEFAULT_LANGUAGE]
  const template = set[row.date_state] || set.today
  const values = {
    name: row.customer_display || row.customer || 'customer',
    company: company || 'us',
    amount: row.amount == null ? 'the agreed amount' : money(row.amount, row.currency),
    units: unitText(row) || 'your property',
    contract: row.contract_id,
    date: shortDate(row.due_date),
  }
  return template.replace(/\{(\w+)\}/g, (whole, key) => (key in values ? values[key] : whole))
}

/**
 * Call and WhatsApp links for a row, reusing the Contact rules in channels.js: a number is
 * used only in an unambiguous form, and WhatsApp only in international form (+252…). When
 * the server withheld the contact, or the number is not usable, the link is null.
 */
export function rowLinks(row, company) {
  const contact = row?.contact
  if (!contact?.available) return { call: null, whatsapp: null }
  const links = contactLinks({ mobile_no: contact.mobile_no, phone: contact.phone, unsubscribed: contact.unsubscribed })
  const call = links.find((link) => link.label === 'Call')?.href || null
  const chat = links.find((link) => link.label === 'WhatsApp')?.href || null
  const whatsapp = chat && /^https:\/\/wa\.me\/[1-9]\d{6,14}$/.test(chat) ? `${chat}?text=${encodeURIComponent(reminderText(row, company))}` : null
  return { call, whatsapp }
}

/** Rows grouped by due date, dates in order; rows keep the server's order within a date. */
export function groupByDate(rows) {
  const groups = new Map()
  for (const row of rows || []) {
    if (!groups.has(row.due_date)) groups.set(row.due_date, [])
    groups.get(row.due_date).push(row)
  }
  return [...groups.entries()].sort(([a], [b]) => String(a).localeCompare(String(b))).map(([date, items]) => ({ date, rows: items }))
}
