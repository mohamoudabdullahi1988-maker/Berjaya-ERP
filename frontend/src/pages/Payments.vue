<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { ApiError } from '../api'
import { boot } from '../boot'
import CompanyPicker from '../components/CompanyPicker.vue'
import ListStates from '../components/ListStates.vue'
import PaymentNoticeRow from '../components/PaymentNoticeRow.vue'
import { company } from '../company'
import { getNotices, groupTitle, queueItems, visibleTabs } from '../payments'

// Payment notices (G50): what Sales reported and what waits for Finance. The server decides
// which notices each user may read; a tab the server refuses is hidden.
const route = useRoute()
const router = useRouter()

// The notice create permission, when the boot data carries it (Sales only; null when unknown).
const notices = boot?.lists?.payment_notices
const canReport = notices ? Boolean(notices.create) : null
const denied = ref([])
const tabs = computed(() => visibleTabs({ canReport, denied: denied.value }))
const tab = computed(() => tabs.value.find((item) => item.key === route.query.tab)?.key ?? tabs.value[0]?.key ?? null)

const data = ref(null)
const error = ref(null)
const loading = ref(false)
const open = ref(new Set())
let request = 0

const state = computed(() => {
  if (error.value) return error.value.kind === 'denied' ? 'unavailable' : 'error'
  if (!data.value) return 'loading'
  return data.value.rows.length ? 'ready' : 'empty'
})
const items = computed(() => {
  if (!data.value) return []
  if (tab.value === 'queue') return queueItems(data.value.rows, data.value.groups)
  return data.value.rows.map((row) => ({ kind: 'notice', key: row.name, row }))
})
const waiting = computed(() => (data.value?.rows ?? []).filter((row) => row.needs_attention).length)

function openTab(key) {
  router.replace({ query: { ...route.query, tab: key } })
}
function toggle(key) {
  const next = new Set(open.value)
  next.has(key) ? next.delete(key) : next.add(key)
  open.value = next
}

async function load() {
  const id = ++request
  data.value = null
  error.value = null
  open.value = new Set()
  if (!tab.value) return
  loading.value = true
  const scope = tab.value
  try {
    const answer = await getNotices(scope, { company: company.value || undefined })
    if (id !== request) return
    if (!answer || !Array.isArray(answer.rows)) throw new ApiError('server', 'The server sent an unexpected answer.')
    data.value = { rows: answer.rows, groups: Array.isArray(answer.groups) ? answer.groups : [] }
  } catch (err) {
    if (id !== request) return
    // A scope this role may not use: hide its tab and show the next one.
    if (err instanceof ApiError && err.kind === 'denied' && tabs.value.length > 1) {
      denied.value = [...denied.value, scope]
      return
    }
    error.value = err instanceof ApiError ? err : new ApiError('server', 'Something went wrong.')
  } finally {
    if (id === request) loading.value = false
  }
}

watch([tab, company], load, { immediate: true })
</script>

<template>
  <section class="page">
    <header class="bj-head">
      <div>
        <h1 class="page__title">Payments</h1>
        <p class="bj-sub">Payments customers made, reported by Sales and confirmed by Finance in ERPNext</p>
      </div>
      <div class="bj-toolbar">
        <CompanyPicker />
        <RouterLink v-if="canReport !== false" class="bj-btn bj-btn--primary" :to="{ name: 'payment-new' }">
          <span class="lucide-plus" aria-hidden="true" />Take payment
        </RouterLink>
        <button type="button" class="bj-btn" :disabled="loading" @click="load">Refresh</button>
      </div>
    </header>

    <div class="page__card">
      <div v-if="tabs.length > 1" class="bj-tabs tabs" role="tablist" aria-label="Payment lists">
        <button v-for="item in tabs" :key="item.key" type="button" class="bj-tab" role="tab" :aria-selected="tab === item.key" @click="openTab(item.key)">
          {{ item.label }}
        </button>
      </div>

      <ListStates
        :state="tabs.length ? state : 'unavailable'"
        :error="error"
        noun="payments"
        icon="lucide-banknote"
        :empty-message="tabs.find((item) => item.key === tab)?.empty"
        @retry="load"
      >
        <p v-if="tab === 'queue'" class="hint">
          Oldest first. Bank and Cash one by one; ZAAD and eDahab grouped by day.
          <strong v-if="waiting">{{ waiting }} waiting more than 1 business day.</strong>
        </p>
        <ul class="rows">
          <li v-for="item in items" :key="item.key">
            <PaymentNoticeRow v-if="item.kind === 'notice'" :row="item.row" />
            <template v-else>
              <button type="button" class="group" :aria-expanded="open.has(item.key)" @click="toggle(item.key)">
                <span class="group__icon" :class="open.has(item.key) ? 'lucide-chevron-down' : 'lucide-chevron-right'" aria-hidden="true" />
                <span class="group__title">{{ groupTitle(item) }}</span>
                <span v-if="item.needs_attention" class="group__wait"><span class="lucide-clock" aria-hidden="true" />Waiting</span>
              </button>
              <ul v-if="open.has(item.key)" class="group__rows">
                <li v-for="row in item.rows" :key="row.name"><PaymentNoticeRow :row="row" /></li>
              </ul>
            </template>
          </li>
        </ul>
        <p class="bj-foot">
          <span>{{ data.rows.length }} {{ data.rows.length === 1 ? 'payment' : 'payments' }}</span>
          <span>Berjaya posts nothing; Finance submits each payment in ERPNext.</span>
        </p>
      </ListStates>
    </div>
  </section>
</template>

<style scoped>
.tabs {
  overflow-x: auto;
}
.hint {
  margin: 0;
  padding: 12px 16px;
  font-size: 13px;
  color: var(--bj-muted);
  border-bottom: 1px solid var(--bj-line);
}
.rows,
.group__rows {
  margin: 0;
  padding: 0;
  list-style: none;
}
.group {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 44px;
  padding: 12px 16px;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  text-align: left;
  color: var(--bj-ink);
  background: var(--bj-ground);
  border: 0;
  border-bottom: 1px solid var(--bj-line);
  cursor: pointer;
}
.group__icon {
  flex: none;
  width: 16px;
  height: 16px;
}
.group__title {
  flex: 1;
  overflow-wrap: anywhere;
}
.group__wait {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  font-size: 12px;
  font-weight: 500;
  color: var(--bj-chip-amber-ink);
  background: var(--bj-chip-amber-bg);
  border-radius: 999px;
}
.group__wait > span {
  width: 12px;
  height: 12px;
}
.group__rows {
  padding-left: 16px;
  background: var(--bj-card);
}
</style>
