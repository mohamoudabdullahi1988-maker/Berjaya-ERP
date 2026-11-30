// Customer answer card (docs/CUSTOMER-CARD_v0.1.md): pure helpers for the card and its
// WhatsApp click-to-chat message. They only format what the server sent; a figure the server
// withheld (null) is left out of the message, never written as zero or "Unavailable".

import { whatsappDigits } from './channels.js'
import { dateText, isAmount, money } from './format.js'

/** "Plot H-112 · SSC-2026-00057 · Installment · Confirmed": the unit beside the agreement number. */
export function agreementTitle(agreement = {}) {
  const type = agreement.kind === 'construction' ? 'Construction' : agreement.type
  return [agreement.unit_label, agreement.name, type, agreement.status].filter(Boolean).join(' · ')
}

/** WhatsApp digits for the card's contact, or null when the number is local, missing or opted out. */
export function contactWhatsapp(contact) {
  if (!contact || contact.unsubscribed) return null
  return whatsappDigits(contact.mobile_no) || whatsappDigits(contact.phone)
}

/** The short message for one agreement. Only figures that are available are mentioned. */
export function whatsappMessage({ customerName, agreement = {} } = {}) {
  const lines = []
  const reference = [agreement.unit_label, agreement.name && `(${agreement.name})`].filter(Boolean).join(' ')
  const from = agreement.company ? `This is ${agreement.company}` : 'This is a message'
  lines.push(`Hello${customerName ? ` ${customerName}` : ''}. ${from}${reference ? ` about ${reference}` : ''}.`)
  const balance = agreement.balance
  if (balance && isAmount(balance.amount)) lines.push(`Remaining balance: ${money(balance.amount, balance.currency)}.`)
  const due = agreement.next_due
  if (due && isAmount(due.amount) && due.due_date) {
    lines.push(`Next payment: ${money(due.amount, agreement.currency)} due on ${dateText(due.due_date)}.`)
  }
  const build = agreement.construction
  if (build?.available && typeof build.progress === 'number') {
    const stage = build.current_stage ? `, current stage ${build.current_stage}` : ''
    lines.push(`House progress: ${build.progress}%${stage}.`)
  }
  lines.push('Thank you.')
  return lines.join('\n')
}

/** https://wa.me/<digits>?text=…, or null when there is no international number. */
export function whatsappLink(digits, text) {
  if (!digits || !/^[1-9]\d{6,14}$/.test(digits)) return null
  return `https://wa.me/${digits}${text ? `?text=${encodeURIComponent(text)}` : ''}`
}
