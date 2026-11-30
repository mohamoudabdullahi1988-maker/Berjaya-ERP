/** A dialable number ("+252630000123" or a local form), or null. Spaces, dots and brackets go. */
export function dialNumber(raw) {
  const number = String(raw ?? '').trim().replace(/[\s().-]/g, '').replace(/^00/, '+')
  return /^\+?[1-9]\d{6,14}$/.test(number) ? number : null
}

/** WhatsApp digits only for an international number ("+252…" or "00252…"); a local number is not guessed. */
export function whatsappDigits(raw) {
  const number = dialNumber(raw)
  return number && number.startsWith('+') ? number.slice(1) : null
}

// Only explicit contact links. Local numbers need a country code before WhatsApp can open.
export function contactLinks(doc = {}) {
  if (doc.status === 'Do Not Contact' || doc.unsubscribed || doc.email_unsubscribed) return []
  const links = []
  const email = String(doc.email_id || '').trim()
  if (/^[^\s@?&#]+@[^\s@?&#]+\.[^\s@?&#]+$/.test(email)) links.push({ label: 'Email', href: `mailto:${encodeURIComponent(email)}` })
  const raw = doc.whatsapp_no || doc.mobile_no || doc.phone || ''
  const number = dialNumber(raw)
  const digits = whatsappDigits(raw)
  if (number) links.push({ label: 'Call', href: `tel:${number}` })
  if (digits) links.push({ label: 'WhatsApp', href: `https://wa.me/${digits}` })
  return links
}
