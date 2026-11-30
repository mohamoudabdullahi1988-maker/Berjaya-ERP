<script setup>
import { computed, ref, watch } from 'vue'

import { apiGet } from '../api'
import { boot } from '../boot'
import { agreementTitle, contactWhatsapp, whatsappLink, whatsappMessage } from '../customer-card'
import { dateText, money } from '../format'

// Customer answer card (docs/CUSTOMER-CARD_v0.1.md): what the customer owes, the next payment,
// the last receipt and the house progress, per agreement. Read only; the server decides what
// this user may see and sends null with a reason for anything it withholds.
const props = defineProps({ customer: { type: String, required: true }, reloadKey: { default: 0 } })

const card = ref(null)
const error = ref('')
const chosen = ref('')
let request = 0

async function load() {
  const id = ++request
  error.value = ''
  try {
    const response = await apiGet('/api/method/sidra_realestate.api.customer_card.get_customer_card', { customer: props.customer })
    if (id !== request) return
    card.value = response.message
    if (!card.value.agreements.some((row) => row.name === chosen.value)) chosen.value = card.value.agreements[0]?.name || ''
  } catch (err) {
    if (id === request) {
      card.value = null
      error.value = err.message || 'The customer card could not be loaded.'
    }
  }
}

watch(() => [props.customer, props.reloadKey], load, { immediate: true })

const digits = computed(() => contactWhatsapp(card.value?.contact))
const selected = computed(() => card.value?.agreements.find((row) => row.name === chosen.value) || null)
const whatsapp = computed(() =>
  selected.value && digits.value
    ? whatsappLink(digits.value, whatsappMessage({ customerName: card.value.customer_name, agreement: selected.value }))
    : null,
)
// Take payment (G50) is for Sales; when the boot data does not say, the server decides. Offered
// only where a balance is known, i.e. Finance has verified the agreement's invoices (G43, G51).
const canTakePayment = boot?.lists?.payment_notices ? Boolean(boot.lists.payment_notices.create) : true
const payRoute = (row) => ({
  name: 'payment-new',
  query: {
    agreement_doctype: row.doctype || (row.kind === 'construction' ? 'Sidra Construction Job' : 'Sidra Sale Contract'),
    agreement: row.name,
  },
})
const route = (row) => ({ name: row.kind === 'construction' ? 'construction-detail' : 'contract-detail', params: { name: row.name } })
</script>

<template>
  <section class="bj-section cc" aria-labelledby="customer-card">
    <h2 id="customer-card">Customer answer card</h2>
    <div class="bj-card">
      <p v-if="error" class="bj-muted" role="status">{{ error }}</p>
      <p v-else-if="!card" class="bj-muted" role="status">Loading…</p>
      <template v-else>
        <p v-for="row in card.unavailable" :key="row.kind" class="bj-muted">{{ row.reason }}</p>
        <p v-if="!card.agreements.length && !card.unavailable.length" class="bj-muted">This customer has no agreements you can see.</p>
        <p v-if="card.truncated.length" class="bj-muted">Only the first {{ card.limit }} agreements of each type are shown.</p>

        <ul class="cc__list">
          <li v-for="row in card.agreements" :key="row.name" class="cc__row">
            <label class="cc__pick">
              <input v-model="chosen" type="radio" name="cc-agreement" :value="row.name" :aria-label="`Choose ${agreementTitle(row)} for the WhatsApp message`" />
              <RouterLink class="bj-link cc__title" :to="route(row)">{{ agreementTitle(row) }}</RouterLink>
            </label>
            <dl class="cc__facts">
              <div>
                <dt>Agreed value</dt>
                <dd>{{ row.agreed_value ? money(row.agreed_value, row.currency) : row.agreed_value_reason }}</dd>
              </div>
              <div>
                <dt>Remaining balance</dt>
                <dd v-if="row.balance"><strong>{{ money(row.balance.amount, row.balance.currency) }}</strong></dd>
                <dd v-else class="bj-muted">{{ row.balance_reason }}</dd>
              </div>
              <div v-if="row.kind === 'sale'">
                <dt>Next payment</dt>
                <dd v-if="row.next_due">{{ money(row.next_due.amount, row.currency) }} on {{ dateText(row.next_due.due_date) }}</dd>
                <dd v-else class="bj-muted">{{ row.next_due_reason }}</dd>
              </div>
              <div v-if="row.scheduled_before_today">
                <dt>Scheduled before today</dt>
                <dd>{{ row.scheduled_before_today.count }} {{ row.scheduled_before_today.count === 1 ? 'payment' : 'payments' }}, {{ money(row.scheduled_before_today.amount, row.currency) }}. The balance shows what is still owed.</dd>
              </div>
              <div>
                <dt>Last receipt</dt>
                <dd v-if="row.last_receipt">{{ money(row.last_receipt.amount, row.last_receipt.currency) }} on {{ dateText(row.last_receipt.posting_date) }} ({{ row.last_receipt.receipt }})</dd>
                <dd v-else class="bj-muted">{{ row.last_receipt_reason }}</dd>
              </div>
              <div v-if="row.construction">
                <dt>House progress</dt>
                <dd v-if="row.construction.available">
                  {{ row.construction.progress }}% recorded ·
                  {{ row.construction.all_completed ? 'All stages completed' : `Now: ${row.construction.current_stage}` }}
                  <template v-if="row.construction.latest_certified">
                    · Last certified: {{ row.construction.latest_certified.stage }}<template v-if="row.construction.latest_certified.certified_on"> on {{ dateText(row.construction.latest_certified.certified_on) }}</template>
                  </template>
                </dd>
                <dd v-else class="bj-muted">{{ row.construction.reason }}</dd>
              </div>
            </dl>
            <RouterLink v-if="canTakePayment && row.balance" class="bj-btn cc__pay" :to="payRoute(row)">Take payment</RouterLink>
          </li>
        </ul>

        <div v-if="card.agreements.length" class="cc__send">
          <a v-if="whatsapp" class="bj-btn bj-btn--primary" :href="whatsapp" target="_blank" rel="noopener noreferrer">
            <span class="lucide-message-circle" aria-hidden="true" />Send on WhatsApp
          </a>
          <p class="bj-muted">
            <template v-if="whatsapp">Opens WhatsApp with a short message about the chosen agreement. Check it before you send; Berjaya does not send or keep it.</template>
            <template v-else-if="card.contact_reason">{{ card.contact_reason }}</template>
            <template v-else>Add the customer's mobile number with its country code (+252…) to send on WhatsApp.</template>
          </p>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.cc__list {
  list-style: none;
  margin: 0;
  padding: 0;
}
.cc__row {
  padding: 12px 0;
  border-bottom: 1px solid var(--bj-line);
}
.cc__row:last-child {
  border-bottom: 0;
}
.cc__pick {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
}
.cc__pick input {
  width: 22px;
  height: 22px;
  flex: none;
}
.cc__title {
  font-weight: 600;
  overflow-wrap: anywhere;
}
.cc__facts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 8px 16px;
  margin: 8px 0 0;
}
.cc__facts dt {
  font-size: 12px;
  color: var(--bj-muted);
}
.cc__facts dd {
  margin: 2px 0 0;
  overflow-wrap: anywhere;
}
.cc__send {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin-top: 12px;
}
.cc__send .bj-btn {
  min-height: 44px;
}
.cc__send p {
  flex: 1 1 220px;
  margin: 0;
  font-size: 13px;
}
</style>
