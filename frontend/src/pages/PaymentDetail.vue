<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { ApiError } from '../api'
import ListStates from '../components/ListStates.vue'
import { dateText, dateTimeText, fileLink, money, textValue } from '../format'
import {
  EVENT_TEXT,
  actionMap,
  agreementLine,
  agreementRoute,
  draftUrl,
  editPaymentRoute,
  getNotice,
  prepareDraftPayment,
  receiptUrl,
  returnNotice,
  statusOf,
  waitingText,
  whatsappPhone,
  whatsappReceiptUrl,
} from '../payments'

// One payment notice: what Sales reported, where Finance is with it, and the next step the server
// allows this user. Buttons come only from the server's `actions`; Berjaya submits nothing.
const route = useRoute()
const name = computed(() => String(route.params.name))

const data = ref(null)
const error = ref(null)
const busy = ref('')
const actionError = ref('')
const draft = ref(null) // {payment_entry, desk_url} just prepared
const returning = ref(false)
const reason = ref('')
let request = 0

const notice = computed(() => (data.value ? data.value.notice ?? data.value : null))
const events = computed(() => data.value?.events ?? notice.value?.events ?? [])
const actions = computed(() => actionMap(data.value?.actions ?? notice.value?.actions))
const status = computed(() => statusOf(notice.value?.status))
const openDraftUrl = computed(() => (draft.value ? draftUrl(draft.value, null) : null) ?? (actions.value.open_draft ? draftUrl(actions.value.open_draft, notice.value) : null))
const whatsapp = computed(() => (actions.value.whatsapp ? whatsappReceiptUrl(whatsappPhone(actions.value.whatsapp, notice.value), notice.value) : null))
const evidence = computed(() => fileLink(notice.value?.evidence))
const state = computed(() => {
  if (error.value) return error.value.kind === 'denied' ? 'unavailable' : 'error'
  return notice.value ? 'ready' : 'loading'
})

async function load() {
  const id = ++request
  error.value = null
  try {
    const answer = await getNotice(name.value)
    if (id !== request) return
    if (!answer || typeof answer !== 'object') throw new ApiError('server', 'The server sent an unexpected answer.')
    data.value = answer
  } catch (err) {
    if (id === request) error.value = err instanceof ApiError ? err : new ApiError('server', 'Something went wrong.')
  }
}

async function prepare() {
  busy.value = 'prepare'
  actionError.value = ''
  try {
    const answer = await prepareDraftPayment(name.value)
    draft.value = answer && typeof answer === 'object' ? answer : null
    await load()
  } catch (err) {
    actionError.value = `The draft payment was not prepared: ${err instanceof ApiError ? err.message : 'Something went wrong.'}`
  } finally {
    busy.value = ''
  }
}

async function sendBack() {
  actionError.value = ''
  if (!reason.value.trim()) {
    actionError.value = 'Write why the payment is going back, so Sales can correct it.'
    return
  }
  busy.value = 'return'
  try {
    await returnNotice(name.value, reason.value.trim())
    returning.value = false
    reason.value = ''
    await load()
  } catch (err) {
    actionError.value = `The payment was not returned: ${err instanceof ApiError ? err.message : 'Something went wrong.'}`
  } finally {
    busy.value = ''
  }
}

watch(name, () => {
  data.value = null
  draft.value = null
  returning.value = false
  actionError.value = ''
  load()
}, { immediate: true })
</script>

<template>
  <section class="page pay">
    <header class="bj-head">
      <div>
        <RouterLink class="bj-crumb" :to="{ name: 'payments' }">Payments</RouterLink>
        <h1 class="page__title">{{ notice ? agreementLine(notice) || name : name }}</h1>
        <p class="bj-sub">Payment notice {{ name }}</p>
      </div>
    </header>

    <div v-if="state !== 'ready'" class="page__card">
      <ListStates :state="state" :error="error" noun="payment details" icon="lucide-banknote" @retry="load" />
    </div>

    <template v-else>
      <p v-if="route.query.sent" class="bj-note" role="status">
        <span class="lucide-check" aria-hidden="true" /><span>Sent to Finance. You will see here when Finance confirms it.</span>
      </p>

      <section class="page__card block">
        <div class="status">
          <span class="bj-chip" :class="'bj-chip--' + status.tone">{{ status.text }}</span>
          <span v-if="notice.needs_attention && waitingText(notice.waiting_business_days)" class="wait">
            <span class="lucide-clock" aria-hidden="true" />{{ waitingText(notice.waiting_business_days) }}
          </span>
          <span class="bj-muted">{{ status.help }}</span>
        </div>
        <p v-if="notice.status === 'Returned' && notice.return_reason" class="returned" role="note">
          <strong>Why Finance returned it:</strong> {{ notice.return_reason }}
        </p>

        <dl class="bj-kv figures">
          <div><dt>Amount</dt><dd>{{ money(notice.amount, notice.currency) }}</dd></div>
          <div><dt>Method</dt><dd>{{ textValue(notice.mode_of_payment) }}</dd></div>
          <div><dt>Date received</dt><dd>{{ dateText(notice.received_on) }}</dd></div>
          <div><dt>Payer reference</dt><dd>{{ notice.payer_reference || '—' }}</dd></div>
          <div><dt>Customer</dt><dd>{{ textValue(notice.customer_name || notice.customer) }}</dd></div>
          <div><dt>Plot / house</dt><dd>{{ notice.unit_label || '—' }}</dd></div>
          <div>
            <dt>Agreement</dt>
            <dd>
              <RouterLink v-if="agreementRoute(notice)" class="bj-link" :to="agreementRoute(notice)">{{ notice.agreement }}</RouterLink>
              <span v-else>{{ textValue(notice.agreement) }}</span>
            </dd>
          </div>
          <div><dt>Installment</dt><dd>{{ [notice.payment_term, notice.sales_invoice].filter(Boolean).join(' · ') || '—' }}</dd></div>
          <div><dt>Reported by</dt><dd>{{ textValue(notice.reported_by) }}</dd></div>
          <div v-if="notice.payment_entry"><dt>ERPNext payment</dt><dd>{{ notice.payment_entry }}</dd></div>
          <div>
            <dt>Evidence</dt>
            <dd>
              <a v-if="evidence" class="bj-link" :href="evidence" target="_blank" rel="noopener">Open evidence</a>
              <span v-else class="bj-unavailable">{{ notice.evidence ? 'Unavailable' : 'Not attached' }}</span>
            </dd>
          </div>
        </dl>
      </section>

      <section v-if="Object.keys(actions).length || openDraftUrl" class="page__card block">
        <h2 class="block__title">Next step</h2>
        <div class="actions">
          <RouterLink v-if="actions.edit" class="bj-btn" :to="editPaymentRoute(name)"><span class="lucide-pencil" aria-hidden="true" />Edit</RouterLink>
          <button v-if="actions.prepare_draft && !openDraftUrl" type="button" class="bj-btn bj-btn--primary" :disabled="Boolean(busy)" @click="prepare">
            {{ busy === 'prepare' ? 'Preparing…' : 'Prepare draft payment' }}
          </button>
          <a v-if="openDraftUrl" class="bj-btn bj-btn--primary" :href="openDraftUrl" target="_blank" rel="noopener">
            <span class="lucide-external-link" aria-hidden="true" />Open draft in ERPNext
          </a>
          <button v-if="actions.return && !returning" type="button" class="bj-btn" :disabled="Boolean(busy)" @click="returning = true">Return to Sales</button>
          <a v-if="actions.receipt" class="bj-btn" :href="receiptUrl(name)" target="_blank" rel="noopener"><span class="lucide-download" aria-hidden="true" />Download receipt</a>
          <a v-if="whatsapp" class="bj-btn" :href="whatsapp" target="_blank" rel="noopener"><span class="lucide-message-circle" aria-hidden="true" />Send receipt on WhatsApp</a>
        </div>
        <p v-if="openDraftUrl" class="bj-note"><span class="lucide-info" aria-hidden="true" /><span>Check it and submit it in ERPNext. The payment is confirmed here when you submit it there.</span></p>
        <p v-if="actions.whatsapp && !whatsapp" class="bj-muted small">
          No WhatsApp number in international form (+252…) is on the customer's record, so the receipt cannot be sent from here.
        </p>
        <form v-if="returning" class="return" @submit.prevent="sendBack">
          <label for="return-reason" class="return__label">Why is it going back to Sales?</label>
          <textarea id="return-reason" v-model="reason" class="bj-input return__text" rows="3" placeholder="e.g. No ZAAD payment with this reference on 29 Nov" />
          <div class="actions">
            <button type="submit" class="bj-btn bj-btn--primary" :disabled="Boolean(busy)">{{ busy === 'return' ? 'Returning…' : 'Return' }}</button>
            <button type="button" class="bj-btn" @click="returning = false; reason = ''">Keep it</button>
          </div>
        </form>
        <p v-if="actionError" class="error" role="alert">{{ actionError }}</p>
      </section>

      <section class="page__card block">
        <h2 class="block__title">History</h2>
        <p v-if="!events.length" class="bj-muted small">Nothing has happened to this payment yet.</p>
        <ol v-else class="timeline">
          <li v-for="(event, index) in events" :key="index">
            <strong>{{ EVENT_TEXT[event.event] || event.event }}</strong>
            <span class="bj-small">{{ [dateTimeText(event.at), event.user, event.payment_entry].filter((part) => part && part !== '—').join(' · ') }}</span>
            <span v-if="event.note" class="small">{{ event.note }}</span>
          </li>
        </ol>
      </section>
    </template>
  </section>
</template>

<style scoped>
.pay {
  max-width: 860px;
}
.block {
  margin-top: 16px;
  padding: 16px;
}
.block__title {
  margin: 0 0 12px;
  font-size: 16px;
}
.status {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin-bottom: 16px;
  font-size: 14px;
}
.wait {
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
.wait > span {
  width: 12px;
  height: 12px;
}
.returned {
  margin: 0 0 16px;
  padding: 12px 14px;
  font-size: 14px;
  color: var(--bj-ink);
  background: var(--bj-state-blocked-tint);
  border-left: 3px solid var(--bj-state-blocked);
  border-radius: 6px;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.small {
  font-size: 13px;
}
.return {
  margin-top: 16px;
}
.return__label {
  display: block;
  margin-bottom: 4px;
  font-size: 13px;
  font-weight: 500;
}
.return__text {
  width: 100%;
  margin-bottom: 8px;
  resize: vertical;
}
.error {
  margin: 12px 0 0;
  font-size: 13px;
  color: var(--bj-state-blocked);
}
.timeline {
  margin: 0;
  padding: 0 0 0 18px;
  list-style: none;
  border-left: 2px solid var(--bj-line);
}
.timeline li {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 0 0 14px;
  font-size: 14px;
}
.timeline li::before {
  content: '';
  position: absolute;
  left: -24px;
  top: 5px;
  width: 10px;
  height: 10px;
  background: var(--bj-terracotta);
  border-radius: 50%;
}
</style>
