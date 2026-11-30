// UX-08 (29 Nov 2026): what a workspace tile's colour may say. A tile's `tone` is decoration only
// and no longer paints the tile. A tile the page marks `status: 'alert'` (overdue, failed) shows red,
// and one marked `status: 'warn'` (defects, drafts awaiting approval) amber, only while its figure
// is above zero. Every other tile is plain, with the terracotta brand edge.

/** 'alert', 'warn' or 'plain' for a tile `{ status, value }`. */
export function tileState(tile) {
  if (!(Number(tile?.value) > 0)) return 'plain'
  return tile?.status === 'alert' || tile?.status === 'warn' ? tile.status : 'plain'
}
