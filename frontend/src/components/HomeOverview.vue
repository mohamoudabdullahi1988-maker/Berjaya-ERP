<script setup>
// The live top of Home (29 Nov 2026): headline figures, what needs attention and the six-month
// trend, from the dashboard server answer (the Live dashboard page was folded into Executive, G46). A source the user's role cannot read
// is left out or shown as Unavailable; it never shows as zero.
import { computed, ref, watch } from 'vue'

import { apiGet } from '../api'
import { boot } from '../boot'
import { company } from '../company'
import { dateTimeText, isAmount, money, sitePath } from '../format'
import { attention, exposureFlags, greeting, headlineTiles, trend } from '../home'
import AttentionItem from './AttentionItem.vue'

const METHOD = '/api/method/sidra_realestate.api.staff_dashboard.get_dashboard'
const data = ref(null)
const loading = ref(false)
const failed = ref(false)
let request = 0

async function load(keep = false) {
  const id = ++request
  if (!keep) data.value = null // an action's refresh keeps the page in place
  failed.value = false
  if (!company.value) return
  loading.value = !keep
  try {
    const { message } = await apiGet(METHOD, { company: company.value, period: 'this_month' })
    if (id === request) data.value = message && typeof message === 'object' ? message : null
  } catch {
    if (id === request) failed.value = true
  } finally {
    if (id === request) loading.value = false
  }
}
watch(company, () => load(), { immediate: true }) // not load(company): that would read as keep

const hello = greeting(new Date().getHours(), boot?.user?.full_name)
const cur = computed(() => data.value?.currency)
const tiles = computed(() => (data.value ? headlineTiles(data.value) : []))
const todo = computed(() => attention(data.value))
const flags = computed(() => exposureFlags(data.value))
const months = computed(() => trend(data.value))
const show = (tile) => {
  if (tile.kind === 'money') return isAmount(tile.value) ? money(tile.value, cur.value) : 'Unavailable'
  return typeof tile.value === 'number' || (typeof tile.value === 'string' && tile.value !== '') ? String(tile.value) : 'Unavailable'
}
const short = (value) => (isAmount(value) ? money(value, cur.value) : 'Unavailable')
</script>

<template>
  <section class="home" aria-labelledby="home-hello">
    <div class="home__hello">
      <p id="home-hello" class="home__greeting">{{ hello }}</p>
      <p class="bj-muted small">
        <template v-if="data?.as_of">{{ data.scope?.company_name || company }} · figures as at {{ dateTimeText(data.as_of) }}</template>
        <template v-else-if="loading">Loading today's figures…</template>
        <template v-else-if="failed">Today's figures could not be loaded. The reports below still work.</template>
      </p>
    </div>

    <div v-if="loading" class="home__tiles" aria-hidden="true">
      <div v-for="i in 6" :key="i" class="home__tile home__tile--loading" />
    </div>
    <div v-else-if="tiles.length" class="home__tiles">
      <component
        :is="tile.path && sitePath(tile.path) ? 'a' : 'div'"
        v-for="tile in tiles" :key="tile.key"
        :href="tile.path ? sitePath(tile.path) : undefined"
        class="home__tile"
        :class="{ 'home__tile--alert': tile.alert && !tile.target, 'home__tile--link': tile.path && sitePath(tile.path), ['home__tile--' + tile.target?.status]: tile.target }"
      >
        <span class="home__label">{{ tile.label }}</span>
        <strong class="home__value" :class="{ 'bj-unavailable': show(tile) === 'Unavailable' }">{{ show(tile) }}</strong>
        <!-- UX-10: target and its state; "draft" until Sidra management confirms the targets. -->
        <span v-if="tile.target" class="home__target">
          <i :class="'home__dot home__dot--' + tile.target.status" aria-hidden="true" />{{ tile.target.statusText }} ·
          {{ tile.target.prefix }} {{ show({ kind: tile.kind, value: tile.target.value }) }}<em v-if="tile.target.draft" class="home__draft">draft</em>
        </span>
        <span v-if="tile.note" class="home__note">{{ tile.note }}</span>
      </component>
    </div>

    <div v-if="todo.available || months.length" class="home__row">
      <article v-if="todo.available" class="bj-card home__card">
        <header class="home__card-head">
          <h2>Needs attention</h2>
          <span v-if="todo.total" class="home__count">{{ todo.total }}</span>
        </header>
        <ul v-if="flags.length" class="home__flags">
          <li v-for="f in flags" :key="f.label">
            <a v-if="sitePath(f.drilldown?.path)" :href="sitePath(f.drilldown.path)">{{ f.label }} <strong>{{ f.value }}</strong></a>
            <span v-else>{{ f.label }} <strong>{{ f.value }}</strong></span>
          </li>
        </ul>
        <ol v-if="todo.items.length" class="home__todo">
          <AttentionItem v-for="item in todo.items" :key="item.id" :item="item" @changed="load(true)" />
        </ol>
        <p v-else class="bj-muted">Nothing needs attention right now.</p>
        <p v-if="todo.snoozed" class="bj-muted small">{{ todo.snoozed }} snoozed by you.</p>
        <RouterLink v-if="todo.total > todo.items.length" class="bj-link small" :to="{ name: 'executive' }">See all {{ todo.total }} on Executive</RouterLink>
      </article>

      <article v-if="months.length" class="bj-card home__card">
        <header class="home__card-head">
          <h2>Sales and receipts</h2>
          <span class="bj-muted small">last six months</span>
        </header>
        <ol class="home__months" aria-label="Signed sales and receipts per month">
          <li v-for="m in months" :key="m.label" :class="{ partial: m.partial }" :title="`${m.label}${m.partial ? ' (to date)' : ''}: sales ${short(m.sales)}, received ${short(m.received)}`">
            <span class="home__cols" aria-hidden="true">
              <i class="home__col home__col--sales" :style="{ height: m.salesHeight + '%' }" />
              <i class="home__col home__col--received" :style="{ height: m.receivedHeight + '%' }" />
            </span>
            <span class="home__month">{{ m.label.slice(0, 3) }}</span>
          </li>
        </ol>
        <p class="home__legend small"><i class="home__swatch home__col--sales" />Signed sales <i class="home__swatch home__col--received" />Received</p>
      </article>
    </div>
  </section>
</template>

<style scoped>
.home { display: grid; gap: 16px; margin-bottom: 28px; }
.home__greeting { margin: 0; font: 600 22px var(--bj-font-heading); color: var(--bj-ink); }
.home__hello p { margin: 0; }
.home__hello .small { margin-top: 4px; }
.home__tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); gap: 12px; }
.home__tile { display: grid; align-content: start; gap: 6px; min-height: 104px; padding: 14px 16px; border: 1px solid var(--bj-line); border-left: 4px solid var(--bj-terracotta); border-radius: 10px; background: var(--bj-card); color: var(--bj-ink); text-decoration: none; }
.home__tile--link:hover { border-color: var(--bj-terracotta); background: var(--bj-terracotta-tint); }
.home__tile--alert { border-left-color: var(--bj-state-blocked); }
.home__tile--alert .home__value { color: var(--bj-state-blocked); }
.home__tile--loading { background: linear-gradient(90deg, var(--bj-ground), var(--bj-card), var(--bj-ground)); background-size: 200% 100%; animation: shimmer 1.2s infinite linear; border-left-color: var(--bj-line); }
@keyframes shimmer { from { background-position: 100% 0; } to { background-position: -100% 0; } }
@media (prefers-reduced-motion: reduce) { .home__tile--loading { animation: none; } }
.home__label { font-size: 13px; color: var(--bj-muted); }
.home__value { font: 650 24px var(--bj-font-heading); font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.home__value.bj-unavailable { font-size: 16px; }
.home__note { font-size: 12px; color: var(--bj-muted); }
/* UX-10: target state on the tile edge and a dot, with the words beside it (colour is not the only signal). */
.home__tile--green { border-left-color: var(--bj-state-completed); }
.home__tile--amber { border-left-color: var(--bj-c-amber); }
.home__tile--red { border-left-color: var(--bj-state-blocked); }
.home__tile--red .home__value { color: var(--bj-state-blocked); }
.home__target { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; font-size: 12.5px; font-weight: 600; color: var(--bj-ink); }
.home__dot { width: 8px; height: 8px; border-radius: 50%; }
.home__dot--green { background: var(--bj-state-completed); }
.home__dot--amber { background: var(--bj-c-amber); }
.home__dot--red { background: var(--bj-state-blocked); }
.home__draft { margin-left: 4px; padding: 0 6px; border-radius: 999px; background: var(--bj-ground); color: var(--bj-muted); font-size: 11px; font-style: normal; font-weight: 600; }
.home__row { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 12px; }
.home__card { display: grid; align-content: start; gap: 10px; }
.home__card-head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.home__card-head h2 { margin: 0; font-size: 16px; font-weight: 650; }
.home__count { min-width: 28px; padding: 2px 8px; border-radius: 999px; background: var(--bj-chip-red-bg); color: var(--bj-chip-red-ink); font-weight: 650; font-size: 13px; text-align: center; }
.home__flags { display: flex; flex-wrap: wrap; gap: 6px; margin: 0; padding: 0; list-style: none; font-size: 12.5px; }
.home__flags li > * { display: inline-block; padding: 4px 10px; border-radius: 999px; background: var(--bj-chip-amber-bg); color: var(--bj-chip-amber-ink); text-decoration: none; }
.home__todo { display: grid; gap: 4px; margin: 0; padding: 0; list-style: none; }
.home__months { display: grid; grid-template-columns: repeat(6, 1fr); gap: 6px; margin: 0; padding: 0; list-style: none; }
.home__months li { display: grid; gap: 4px; }
.home__cols { display: flex; align-items: flex-end; justify-content: center; gap: 3px; height: 110px; border-bottom: 1px solid var(--bj-line); }
.home__col { display: block; width: 36%; max-width: 18px; border-radius: 3px 3px 0 0; }
.home__col--sales { background: var(--bj-terracotta); }
.home__col--received { background: var(--bj-charcoal); }
.partial .home__col { opacity: 0.55; }
.home__month { text-align: center; font-size: 12px; color: var(--bj-muted); }
.home__legend { display: flex; align-items: center; gap: 6px; margin: 0; color: var(--bj-muted); }
.home__swatch { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-left: 8px; }
.home__swatch:first-child { margin-left: 0; }
@media (max-width: 640px) {
  .home__tile, .home__flags li > * { min-height: 44px; }
  .home__value { font-size: 20px; }
}
</style>
