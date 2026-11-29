<script setup>
import { computed } from 'vue'
import { formatValue } from '../format'
import { linkTo } from '../link'
import { tileState } from '../tileState'

const props = defineProps({ tile: { type: Object, required: true } })
const text = computed(() => formatValue(props.tile.value, props.tile.kind) + (props.tile.suffix ?? ''))
// UX-08 (29 Nov 2026): one calm card style, as on Home. Colour only says something: red or amber
// for a warning figure above zero; every other tile carries the terracotta brand edge.
const state = computed(() => tileState(props.tile))
</script>

<template>
  <RouterLink :to="linkTo(tile.to) ?? ''" class="kpi" :class="'kpi--' + state">
    <span class="kpi__label">{{ tile.label }}</span>
    <strong class="kpi__value">{{ text }}</strong>
    <span class="kpi__go lucide-arrow-up-right" aria-hidden="true" />
  </RouterLink>
</template>

<style scoped>
.kpi { position: relative; display: flex; flex-direction: column; justify-content: space-between; gap: 10px; min-height: 92px; padding: 12px 14px; border: 1px solid var(--bj-line); border-left: 4px solid var(--bj-terracotta); border-radius: 10px; background: var(--bj-card); color: var(--bj-ink); text-decoration: none; overflow: hidden; transition: border-color 0.12s ease, background 0.12s ease; }
.kpi:hover { border-color: var(--bj-terracotta); background: var(--bj-terracotta-tint); }
.kpi__label { font-size: 12.5px; color: var(--bj-muted); padding-right: 18px; }
.kpi__value { font: 650 26px/1.1 var(--bj-font-heading); letter-spacing: -0.01em; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.kpi__go { position: absolute; top: 12px; right: 12px; width: 14px; height: 14px; color: var(--bj-muted); }
.kpi--alert { border-left-color: var(--bj-state-blocked); }
.kpi--alert .kpi__value { color: var(--bj-state-blocked); }
.kpi--warn { border-left-color: var(--bj-c-amber); }
.kpi--warn .kpi__value { color: var(--bj-chip-amber-ink); }
@media (prefers-reduced-motion: reduce) { .kpi { transition: none; } }
</style>
