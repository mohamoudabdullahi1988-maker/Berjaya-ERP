<script setup>
import { computed, ref, watch } from 'vue'

import { ApiError, apiGet } from '../api'
import { company } from '../company'
import { WINDOWS, groupByDate, rowLine, rowLinks } from '../due-today'
import { dateText, money } from '../format'
import ListStates from './ListStates.vue'
import StatePanel from './StatePanel.vue'

// Installments due in a short window, with one-tap call and WhatsApp for a reminder sent by
// hand. Berjaya sends nothing itself: WhatsApp opens with the text filled in, staff press send.
const METHOD = '/api/method/sidra_realestate.api.due_today.get_due_list'
const EMPTY = {
  today: 'No installment from a confirmed contract is due today.',
  overdue_7: 'No installment from a confirmed contract was scheduled in the last 7 days.',
  next_7: 'No installment from a confirmed contract is due in the next 7 days.',
}

const windowKey = ref('today')
const data = ref(null)
const error = ref(null)
const loading = ref(false)
let request = 0

const state = computed(() => {
  if (error.value) return error.value.kind === 'denied' ? 'unavailable' : 'error'
  if (!data.value) return 'loading'
  if (data.value.available === false) return 'closed'
  return data.value.rows.length ? 'ready' : 'empty'
})
const groups = computed(() => groupByDate(data.value?.rows))
const links = (row) => rowLinks(row, data.value?.company_display)

async function load() {
  const id = ++request
  data.value = null
  error.value = null
  if (!company.value) return
  loading.value = true
  try {
    const body = await apiGet(METHOD, { company: company.value, window: windowKey.value })
    if (id !== request) return
    const answer = body.message
    if (!answer || !Array.isArray(answer.rows)) throw new ApiError('server', 'The server sent an unexpected answer.')
    data.value = answer
  } catch (err) {
    if (id === request) error.value = err instanceof ApiError ? err : new ApiError('server', 'Something went wrong.')
  } finally {
    if (id === request) loading.value = false
  }
}

watch([company, windowKey], load, { immediate: true })
</script>

<template>
  <section v-if="company" class="due" aria-labelledby="due-title">
    <header class="due__head">
      <div>
        <h2 id="due-title">Due today</h2>
        <p class="bj-sub">Remind buyers by phone or WhatsApp. Berjaya sends nothing; you press send.</p>
      </div>
      <button type="button" class="bj-btn" :disabled="loading" @click="load">Refresh</button>
    </header>
    <div class="page__card">
      <div class="bj-tabs" role="tablist" aria-label="Due window">
        <button
          v-for="item in WINDOWS"
          :key="item.key"
          type="button"
          class="bj-tab"
          role="tab"
          :aria-selected="windowKey === item.key"
          @click="windowKey = item.key"
        >{{ item.label }}</button>
      </div>
      <StatePanel v-if="state === 'closed'" icon="lucide-lock" title="Due installments are unavailable" :message="data.reason" />
      <ListStates v-else :state="state" :error="error" noun="installments" icon="lucide-bell" :empty-message="EMPTY[windowKey]" @retry="load">
        <div v-for="group in groups" :key="group.date" class="due__group">
          <h3 class="due__date">{{ dateText(group.date) }}</h3>
          <ul class="due__list">
            <li v-for="row in group.rows" :key="row.id" class="due__row">
              <p class="due__line">{{ rowLine(row) }}</p>
              <p v-if="!row.contact?.available" class="bj-small due__why">{{ row.contact?.reason || 'No contact number is available.' }}</p>
              <p v-else-if="!links(row).whatsapp" class="bj-small due__why">Add the buyer's number with its country code (+252…) to the Contact for WhatsApp.</p>
              <div class="due__actions">
                <RouterLink class="bj-btn" :to="{ name: 'contract-detail', params: { name: row.contract_id } }">Open contract</RouterLink>
                <a v-if="links(row).call" class="bj-btn" :href="links(row).call">
                  <span class="lucide-phone" aria-hidden="true" />Call
                </a>
                <a v-if="links(row).whatsapp" class="bj-btn bj-btn--primary" :href="links(row).whatsapp" target="_blank" rel="noopener noreferrer">
                  <span class="lucide-message-circle" aria-hidden="true" />WhatsApp
                </a>
              </div>
            </li>
          </ul>
        </div>
        <p class="bj-foot">
          <span>{{ data.summary.count }} {{ data.summary.count === 1 ? 'installment' : 'installments' }}, {{ money(data.summary.amount, data.currency) }} scheduled</span>
          <span v-if="data.allocation_available === false">{{ data.notice }}</span>
        </p>
      </ListStates>
    </div>
  </section>
</template>

<style scoped>
.due {
  margin: 16px 0;
}
.due__head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}
.due__group + .due__group {
  border-top: 1px solid var(--bj-line);
}
.due__date {
  padding: 12px 16px 0;
  font-size: 13px;
  color: var(--bj-muted);
}
.due__list {
  margin: 0;
  padding: 0;
  list-style: none;
}
.due__row {
  padding: 12px 16px;
  border-bottom: 1px solid var(--bj-line);
}
.due__group:last-of-type .due__row:last-child {
  border-bottom: 0;
}
.due__line {
  margin: 0;
  font-size: 14px;
  overflow-wrap: anywhere;
}
.due__why {
  margin: 4px 0 0;
  color: var(--bj-muted);
}
.due__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}
</style>
