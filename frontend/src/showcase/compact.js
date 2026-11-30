// UX-15 (28 Nov 2026): long lists on dashboard cards show their first rows and a "Show all"
// button instead of scrolling inside the page.

/** Rows a compact attention list shows before "Show all". */
export const COMPACT_ITEMS = 6
/** Job-site rows a compact map shows before "Show all". */
export const COMPACT_PINS = 5

/** The rows to render: all of them unless the card is compact and not expanded. */
export function shownItems(rows, compact, expanded, limit) {
  const list = rows ?? []
  return compact && !expanded ? list.slice(0, limit) : list
}
