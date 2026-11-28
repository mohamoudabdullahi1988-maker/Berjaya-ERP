// UX-06 (28 Nov 2026): every tile and chip text/background pair in tokens.css meets WCAG AA 4.5:1.
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const css = readFileSync(new URL('../src/tokens.css', import.meta.url), 'utf8')
const raw = Object.fromEntries([...css.matchAll(/--(bj-[\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]))
const token = (name) => {
  const value = raw[name]
  assert.ok(value, `token --${name} is defined`)
  const ref = value.match(/^var\(--([\w-]+)\)$/)
  return ref ? token(ref[1]) : value
}

const luminance = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
const ratio = (a, b) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}
const AA = 4.5

test('tile colours carry their text at WCAG AA (white, or ink on amber)', () => {
  const tiles = Object.keys(raw).filter((k) => k.startsWith('bj-c-'))
  assert.ok(tiles.length >= 10)
  for (const name of tiles) {
    const text = name === 'bj-c-amber' ? token('bj-ink') : '#ffffff'
    const r = ratio(token(name), text)
    assert.ok(r >= AA, `--${name} ${token(name)} on ${text}: ${r.toFixed(2)}:1 < ${AA}:1`)
  }
})

test('status chips and workflow states meet WCAG AA', () => {
  for (const tone of ['green', 'amber', 'red', 'blue']) {
    const r = ratio(token(`bj-chip-${tone}-bg`), token(`bj-chip-${tone}-ink`))
    assert.ok(r >= AA, `chip ${tone}: ${r.toFixed(2)}:1`)
  }
  for (const state of ['completed', 'current', 'blocked']) {
    const r = ratio(token(`bj-state-${state}`), '#ffffff')
    assert.ok(r >= AA, `state ${state}: ${r.toFixed(2)}:1`)
  }
  assert.ok(ratio(token('bj-muted'), token('bj-card')) >= AA, 'muted text on cards')
  assert.ok(ratio(token('bj-ink'), token('bj-ground')) >= AA, 'body text on the page')
})
