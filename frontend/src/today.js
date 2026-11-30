// The Today page (docs/TODAY-PAGE_v0.1.md): what the signed-in person should do today. The server
// (sidra_realestate.api.today.get_today) decides what this user may read; these helpers only order
// and present its answer. A count the server left out is never shown, and never shown as 0.
import { sitePath } from './format.js'

export const METHOD = '/api/method/sidra_realestate.api.today.get_today'
export const PANEL_ORDER = ['tasks', 'approvals', 'sales', 'finance']
export const PANEL_ICONS = {
  tasks: 'lucide-list-checks',
  approvals: 'lucide-clipboard-check',
  sales: 'lucide-handshake',
  finance: 'lucide-landmark',
}
const BASE = '/berjaya'

/** A readable count: a whole number from the server. Anything else is "not readable". */
export function isCount(value) {
  return Number.isInteger(value) && value >= 0
}

/**
 * Where an item opens. A Berjaya path becomes a router location (`{ to }`); any other path on this
 * site (Desk lists) a plain link (`{ href }`). Off-site or malformed links are dropped.
 */
export function linkFor(href) {
  const path = sitePath(href)
  if (!path) return null
  if (path === BASE) return { to: '/' }
  if (path.startsWith(BASE + '/') || path.startsWith(BASE + '?')) {
    const rest = path.slice(BASE.length)
    return { to: rest.startsWith('/') ? rest : '/' + rest }
  }
  return { href: path }
}

/** Panels in the page's order, each with only its readable, linkable items. Empty panels go. */
export function orderPanels(panels) {
  if (!Array.isArray(panels)) return []
  const rank = (key) => {
    const index = PANEL_ORDER.indexOf(key)
    return index === -1 ? PANEL_ORDER.length : index
  }
  return panels
    .filter((panel) => panel && typeof panel.key === 'string')
    .map((panel) => ({
      ...panel,
      icon: PANEL_ICONS[panel.key] ?? 'lucide-list',
      items: (panel.items ?? [])
        .filter((item) => item && isCount(item.count) && linkFor(item.href))
        .map((item) => ({ ...item, link: linkFor(item.href) })),
      links: (panel.links ?? [])
        .filter((link) => link && linkFor(link.href))
        .map((link) => ({ ...link, link: linkFor(link.href) })),
      tasks: Array.isArray(panel.tasks) ? panel.tasks : null,
    }))
    .filter((panel) => panel.items.length || panel.links.length || panel.tasks)
    .map((panel, index) => ({ panel, index }))
    .sort((a, b) => rank(a.panel.key) - rank(b.panel.key) || a.index - b.index)
    .map(({ panel }) => panel)
}

/** Items waiting across all panels; open tasks are counted once ("due" is a subset). */
export function waitingTotal(panels) {
  return panels.reduce(
    (sum, panel) =>
      sum + panel.items.filter((item) => item.key !== 'due_tasks').reduce((s, item) => s + item.count, 0),
    0,
  )
}

/** The short line under the page title. */
export function summaryText(panels) {
  if (!panels.length) return 'Nothing on your list for today.'
  const total = waitingTotal(panels)
  if (total === 0) return 'Nothing is waiting for you right now.'
  return total === 1 ? '1 thing is waiting for you.' : `${total} things are waiting for you.`
}

/** The count as shown: a readable zero says so in words. */
export function countText(count) {
  return count === 0 ? 'None' : String(count)
}
