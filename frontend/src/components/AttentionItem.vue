<script setup>
// One "Needs attention" item on Home with its owner and actions (UX-12, Mohamoud 29 Nov 2026):
// Assign (ERPNext assignment to staff who can open the record), Snooze (hidden from your Home until
// a date) and Resolve (closes the assignment; the item leaves only when the record is fixed).
import { computed, ref } from 'vue'

import { apiGet, apiPost } from '../api'
import { dateText, sitePath } from '../format'
import { ownerText, snoozeBounds } from '../home'

const props = defineProps({ item: { type: Object, required: true } })
const emit = defineEmits(['changed'])
const METHOD = 'sidra_realestate.api.attention.'

const mode = ref(null) // 'assign' | 'snooze' | null
const users = ref(null)
const chosen = ref('')
const until = ref('')
const busy = ref(false)
const error = ref('')
const bounds = snoozeBounds(new Date())
const owner = computed(() => ownerText(props.item))
const canAct = computed(() => Boolean(props.item.doctype && props.item.reference))
const args = computed(() => ({ doctype: props.item.doctype, name: props.item.reference }))

async function open(next) {
  error.value = ''
  mode.value = mode.value === next ? null : next
  if (mode.value === 'snooze') until.value = bounds.week
  if (mode.value === 'assign' && users.value === null) {
    try {
      users.value = (await apiGet('/api/method/' + METHOD + 'assignable_users', args.value)).message ?? []
    } catch (err) {
      users.value = []
      error.value = err.message
    }
  }
}

async function run(method, extra = {}) {
  busy.value = true
  error.value = ''
  try {
    await apiPost(METHOD + method, { ...args.value, ...extra })
    mode.value = null
    emit('changed')
  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <li class="att">
    <component :is="sitePath(item.drilldown?.path) ? 'a' : 'div'" :href="sitePath(item.drilldown?.path) ?? undefined" class="att__main">
      <span class="att__title">{{ item.title }}</span>
      <span class="bj-muted small">{{ item.reference }} · due {{ dateText(item.due_date) }} · {{ owner }}</span>
    </component>
    <div v-if="canAct" class="att__actions">
      <button type="button" class="att__btn" :aria-expanded="mode === 'assign'" @click="open('assign')">Assign</button>
      <button type="button" class="att__btn" :aria-expanded="mode === 'snooze'" @click="open('snooze')">Snooze</button>
      <button v-if="item.assigned_to?.length" type="button" class="att__btn" :disabled="busy" @click="run('resolve')">Resolve</button>
    </div>
    <form v-if="mode === 'assign'" class="att__form" @submit.prevent="run('assign', { user: chosen })">
      <label :for="'assign-' + item.id">Assign to</label>
      <select :id="'assign-' + item.id" v-model="chosen" class="bj-select" required :disabled="users === null">
        <option value="" disabled>{{ users === null ? 'Loading staff…' : users.length ? 'Choose a person' : 'Nobody else can open this record' }}</option>
        <option v-for="u in users" :key="u.user" :value="u.user">{{ u.full_name }}</option>
      </select>
      <button class="bj-btn" :disabled="busy || !chosen">Assign</button>
    </form>
    <form v-if="mode === 'snooze'" class="att__form" @submit.prevent="run('snooze', { until })">
      <label :for="'snooze-' + item.id">Hide from my Home until</label>
      <input :id="'snooze-' + item.id" v-model="until" class="bj-input" type="date" :min="bounds.min" :max="bounds.max" required />
      <button class="bj-btn" :disabled="busy || !until">Snooze</button>
    </form>
    <p v-if="error" class="att__error" role="alert">{{ error }}</p>
  </li>
</template>

<style scoped>
.att { display: grid; gap: 6px; padding: 8px 10px; border-radius: 8px; border-left: 3px solid var(--bj-state-blocked); background: var(--bj-ground); }
.att__main { display: grid; gap: 2px; color: var(--bj-ink); text-decoration: none; }
a.att__main:hover .att__title { text-decoration: underline; }
.att__title { font-weight: 600; font-size: 14px; }
.att__actions { display: flex; flex-wrap: wrap; gap: 6px; }
.att__btn { padding: 3px 10px; border: 1px solid var(--bj-line); border-radius: 6px; background: var(--bj-card); color: var(--bj-terracotta); font: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer; }
.att__btn:hover:not(:disabled) { background: var(--bj-terracotta-tint); }
.att__btn[aria-expanded='true'] { border-color: var(--bj-terracotta); }
.att__form { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 13px; }
.att__form label { flex-basis: 100%; color: var(--bj-muted); }
.att__error { margin: 0; color: var(--bj-state-blocked); font-size: 13px; }
@media (max-width: 640px) { .att__btn, .att__form .bj-btn, .att__form select, .att__form input { min-height: 44px; } }
</style>
