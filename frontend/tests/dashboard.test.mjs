import test from 'node:test'
import assert from 'node:assert/strict'
import { numeric, format } from '../src/dashboard.js'
test('unknown chart values stay unavailable, never zero', () => {
 for (const value of [null,undefined,'',NaN,false,'unavailable']) { assert.equal(numeric(value),false); assert.equal(format(value,'money','USD'),'Unavailable') }
 assert.equal(format(0,'money','USD'),'USD 0')
 assert.equal(format('1200','money','USD'),'USD 1,200')
 assert.equal(format(-10,'count'),'−10'.replace('−','-'))
})

test('six-month trend pairs sales and receipts on one scale, marking the current month partial (UX-14)', async () => {
  const { pairedMonths } = await import('../src/dashboard.js')
  const rows = pairedMonths([
    { label: 'Oct 2026', sales_value: '2000.00', received: '500.00' },
    { label: 'Nov 2026*', sales_value: '1000.00', received: null },
  ])
  assert.deepEqual(rows.map((r) => [r.label, r.partial]), [['Oct 2026', false], ['Nov 2026', true]])
  assert.equal(rows[0].salesHeight, 100)
  assert.equal(rows[0].receivedHeight, 25) // the same scale as sales, not its own
  assert.equal(rows[1].salesHeight, 50)
  assert.equal(rows[1].received, null)
  assert.equal(rows[1].receivedHeight, 0) // unavailable: no bar, never zero
  assert.deepEqual(pairedMonths(undefined), [])
  assert.ok(pairedMonths([{ label: 'Jan', sales_value: '0', received: '0' }]).every((r) => r.salesHeight === 0))
})
