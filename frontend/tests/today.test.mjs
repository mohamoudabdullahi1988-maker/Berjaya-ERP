// The Today page helpers: order, omission of unreadable counts, and links.
import test from 'node:test'
import assert from 'node:assert/strict'
import { countText, isCount, linkFor, orderPanels, summaryText, waitingTotal } from '../src/today.js'

const item = (key, count, href = '/desk/lead?status=Open') => ({ key, label: key, hint: '', count, href })

test('panels follow the page order and unknown panels go last', () => {
  const panels = orderPanels([
    { key: 'finance', items: [item('a', 1)] },
    { key: 'other', items: [item('b', 1)] },
    { key: 'sales', items: [item('c', 1)] },
    { key: 'tasks', items: [item('d', 1)], tasks: [] },
    { key: 'approvals', items: [item('e', 1)] },
  ])
  assert.deepEqual(panels.map((p) => p.key), ['tasks', 'approvals', 'sales', 'finance', 'other'])
})

test('a count the server left out or could not read is never shown as zero', () => {
  const [sales] = orderPanels([
    { key: 'sales', items: [item('readable', 0), item('missing', null), item('undefined', undefined), item('text', '3'), item('negative', -1), item('fraction', 1.5)] },
  ])
  assert.deepEqual(sales.items.map((i) => i.key), ['readable'])
  assert.equal(sales.items[0].count, 0)
  assert.equal(isCount(0), true)
  assert.equal(isCount(null), false)
})

test('a panel with nothing readable is omitted', () => {
  assert.deepEqual(orderPanels([{ key: 'sales', items: [item('x', null)] }, null, { items: [] }]), [])
  assert.deepEqual(orderPanels(undefined), [])
  const [finance] = orderPanels([{ key: 'finance', items: [], links: [{ key: 's', label: 'Statement', href: '/berjaya/?view=statement' }] }])
  assert.equal(finance.links.length, 1)
  const [tasks] = orderPanels([{ key: 'tasks', items: [], tasks: [] }])
  assert.deepEqual(tasks.tasks, [])
})

test('links: Berjaya paths use the router, Desk paths are plain links, others are dropped', () => {
  assert.deepEqual(linkFor('/berjaya/collections'), { to: '/collections' })
  assert.deepEqual(linkFor('/berjaya/?view=overdue'), { to: '/?view=overdue' })
  assert.deepEqual(linkFor('/berjaya'), { to: '/' })
  assert.deepEqual(linkFor('/berjaya?view=statement'), { to: '/?view=statement' })
  assert.deepEqual(linkFor('/desk/sidra-reservation?status=Active'), { href: '/desk/sidra-reservation?status=Active' })
  assert.equal(linkFor('//evil.example/x'), null)
  assert.equal(linkFor('https://evil.example/x'), null)
  assert.equal(linkFor('javascript:alert(1)'), null)
  assert.equal(linkFor(null), null)
  const [sales] = orderPanels([{ key: 'sales', items: [item('bad', 2, 'https://evil.example'), item('ok', 2)] }])
  assert.deepEqual(sales.items.map((i) => i.key), ['ok'])
})

test('summary counts waiting work once', () => {
  const panels = orderPanels([
    { key: 'tasks', items: [item('open_tasks', 3, '/berjaya/my-work'), item('due_tasks', 2, '/berjaya/my-work')], tasks: [] },
    { key: 'approvals', items: [item('contracts', 1)] },
  ])
  assert.equal(waitingTotal(panels), 4)
  assert.equal(summaryText(panels), '4 things are waiting for you.')
  assert.equal(summaryText([]), 'Nothing on your list for today.')
  assert.equal(summaryText(orderPanels([{ key: 'sales', items: [item('a', 0)] }])), 'Nothing is waiting for you right now.')
  assert.equal(countText(0), 'None')
  assert.equal(countText(7), '7')
})
