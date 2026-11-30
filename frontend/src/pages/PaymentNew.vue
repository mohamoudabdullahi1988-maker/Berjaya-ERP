<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { LoadingIndicator } from 'frappe-ui'

import { ApiError, apiGet } from '../api'
import { boot } from '../boot'
import StatePanel from '../components/StatePanel.vue'
import { dateText, money } from '../format'
import {
  EVIDENCE_ACCEPT,
  METHODS,
  agreementLine,
  evidenceError,
  findAgreements,
  getNotice,
  getPayableTerms,
  paymentRoute,
  reportArgs,
  reportErrors,
  reportPayment,
  submitReport,
  termKey,
  todayIn,
  updateNotice,
  uploadEvidence,
} from '../payments'

// Sales reports a payment the customer says they made (G50, P2). Three steps: find the agreement,
// choose the term the customer is paying (G43), then the amount, method and evidence. Nothing here
// touches the ledger: Finance confirms the notice with a Payment Entry it submits in ERPNext.
const route = useRoute()
const router = useRouter()

const notices = boot?.lists?.payment_notices
const canReport = notices ? Boolean(notices.create) : true // unknown: the server decides
const editing = computed(() => (typeof route.query.edit === 'string' ? route.query.edit : ''))

// Step 1: the agreement.
const query = ref('')
const results = ref(null)
const searching = ref(false)
const searchError = ref('')
const agreement = ref(null)

// Step 2: the term.
const terms = ref(null) // {available, reason, currency, terms}
const termsError = ref('')
const termChoice = ref('')
const term = computed(() => terms.value?.terms?.find((row) => termKey(row) === termChoice.value) ?? null)

// Step 3: the payment.
const today = todayIn()
const form = reactive({ amount: '', mode_of_payment: '', payer_reference: '', received_on: today, evidence: null })
const methods = ref(METHODS)
const errors = ref({})
const sendError = ref('')
const sending = ref(false)
const created = ref('') // a notice already saved by an earlier try: never create a second one
const uploaded = ref(false)
const existingEvidence = ref('')
const loadError = ref('')
const loadingEdit = ref(false)

// A field's message goes as soon as the user changes that field.
for (const field of ['amount', 'mode_of_payment', 'received_on']) {
  watch(() => form[field], () => {
    if (errors.value[field]) errors.value = { ...errors.value, [field]: '' }
  })
}

async function search() {
  const text = query.value.trim()
  searchError.value = ''
  if (text.length < 2) {
    searchError.value = 'Type at least 2 letters or numbers: a name, phone, plot or house number, or contract number.'
    return
  }
  searching.value = true
  try {
    const answer = await findAgreements(text)
    results.value = Array.isArray(answer?.rows) ? answer.rows : []
  } catch (err) {
    searchError.value = err instanceof ApiError ? err.message : 'The search could not be run.'
  } finally {
    searching.value = false
  }
}

async function chooseAgreement(row, keepTerm = '') {
  agreement.value = row
  terms.value = null
  termsError.value = ''
  termChoice.value = keepTerm
  try {
    const answer = await getPayableTerms(row.agreement_doctype, row.agreement)
    terms.value = { ...answer, terms: Array.isArray(answer?.terms) ? answer.terms : [] }
    if (!keepTerm && terms.value.terms.length === 1) pickTerm(terms.value.terms[0])
  } catch (err) {
    termsError.value = err instanceof ApiError ? err.message : 'The installments could not be loaded.'
  }
}

function changeAgreement() {
  if (editing.value || created.value) return
  agreement.value = null
  terms.value = null
  termChoice.value = ''
}

function pickTerm(row) {
  const previous = term.value
  termChoice.value = termKey(row)
  // Default the amount to what the term still owes, unless the user already typed another amount.
  if (!form.amount || (previous && form.amount === String(previous.outstanding))) form.amount = String(row.outstanding ?? '')
  errors.value = { ...errors.value, term: '', amount: '' }
}

function onFile(event) {
  const file = event.target.files?.[0] ?? null
  form.evidence = file
  uploaded.value = false
  errors.value = { ...errors.value, evidence: evidenceError(file, { required: !editing.value && !existingEvidence.value }) }
}

async function loadModes() {
  // The Modes of Payment that exist in ERPNext; if they cannot be read, the four Sidra uses.
  try {
    const body = await apiGet('/api/resource/Mode of Payment', { fields: ['name'], filters: [['enabled', '=', 1]], limit_page_length: 50 })
    const names = (body.data ?? []).map((row) => row.name).filter(Boolean)
    if (names.length) methods.value = names
  } catch {
    // keep the defaults; the server checks the method again
  }
}

async function send() {
  sendError.value = ''
  const evidenceRequired = !editing.value && !existingEvidence.value && !uploaded.value
  errors.value = reportErrors({ ...form, currency: terms.value?.currency }, term.value, { today, evidenceRequired })
  if (Object.values(errors.value).some(Boolean)) {
    sendError.value = 'Some details need attention. Nothing was sent.'
    return
  }
  sending.value = true
  const args = reportArgs(agreement.value, term.value, form)
  let step = 'save'
  try {
    let name = editing.value || created.value
    if (name) {
      // A notice being changed, or one an earlier try saved: update it; the agreement stays.
      const { agreement_doctype: _doctype, agreement: _agreement, ...values } = args
      await updateNotice(name, values)
    } else {
      const answer = await reportPayment(args)
      if (!answer?.name) throw new ApiError('server', 'The server did not return the new payment notice.')
      created.value = name = answer.name
    }
    if (form.evidence && !uploaded.value) {
      step = 'upload'
      await uploadEvidence(name, form.evidence)
      uploaded.value = true
    }
    step = 'submit'
    await submitReport(name)
    router.push({ ...paymentRoute(name), query: { sent: '1' } })
  } catch (err) {
    const reason = err instanceof ApiError ? err.message : 'Something went wrong.'
    if (step === 'save') sendError.value = `The payment was not saved: ${reason} Your details are still here; correct them and send again.`
    else if (step === 'upload') sendError.value = `The payment was saved as ${created.value || editing.value}, but the evidence did not upload: ${reason} Send again to retry the upload.`
    else sendError.value = `The payment was saved, but it was not sent to Finance: ${reason} Send again to retry.`
  } finally {
    sending.value = false
  }
}

onMounted(async () => {
  loadModes()
  if (editing.value) {
    loadingEdit.value = true
    try {
      const answer = await getNotice(editing.value)
      const notice = answer?.notice ?? answer
      if (!['Reported', 'Returned'].includes(notice?.status)) throw new ApiError('server', 'This payment can no longer be changed.')
      Object.assign(form, {
        amount: String(notice.amount ?? ''),
        mode_of_payment: notice.mode_of_payment || '',
        payer_reference: notice.payer_reference || '',
        received_on: notice.received_on || today,
      })
      existingEvidence.value = notice.evidence || ''
      await chooseAgreement(
        { agreement_doctype: notice.agreement_doctype, agreement: notice.agreement, unit_label: notice.unit_label, customer_name: notice.customer_name, customer: notice.customer },
        termKey(notice),
      )
    } catch (err) {
      loadError.value = err instanceof ApiError ? err.message : 'The payment could not be loaded.'
    } finally {
      loadingEdit.value = false
    }
    return
  }
  const { agreement_doctype: doctype, agreement: name } = route.query
  if (typeof doctype === 'string' && typeof name === 'string' && doctype && name) {
    // Opened from an agreement: show its plot and customer when the search finds it.
    let row = { agreement_doctype: doctype, agreement: name }
    try {
      const answer = await findAgreements(name)
      row = (answer?.rows ?? []).find((item) => item.agreement === name && item.agreement_doctype === doctype) ?? row
    } catch {
      // the agreement number alone is enough to go on
    }
    chooseAgreement(row)
  }
})
</script>

<template>
  <section class="page pay">
    <header class="bj-head">
      <div>
        <RouterLink class="bj-crumb" :to="{ name: 'payments' }">Payments</RouterLink>
        <h1 class="page__title">{{ editing ? 'Change payment' : 'Take payment' }}</h1>
        <p class="bj-sub">Record what the customer paid. Finance checks it and confirms it in ERPNext.</p>
      </div>
    </header>

    <div v-if="!canReport" class="page__card">
      <StatePanel icon="lucide-lock" title="Only Sales can report payments" message="Finance confirms payments from the Finance queue." />
    </div>
    <div v-else-if="loadingEdit" class="page__card bj-loading" role="status"><LoadingIndicator /><span>Loading the payment…</span></div>
    <div v-else-if="loadError" class="page__card">
      <StatePanel icon="lucide-triangle-alert" tone="blocked" title="This payment cannot be changed" :message="loadError" />
    </div>

    <template v-else>
      <!-- Step 1 -->
      <section class="page__card step">
        <h2 class="step__title"><span class="step__no">1</span>Customer and agreement</h2>
        <div v-if="agreement" class="chosen">
          <div>
            <strong>{{ agreementLine(agreement) }}</strong>
            <span class="bj-small">{{ agreement.customer_name || agreement.customer }}</span>
          </div>
          <button v-if="!editing && !created" type="button" class="bj-btn" @click="changeAgreement">Change</button>
        </div>
        <form v-else class="search" role="search" @submit.prevent="search">
          <label for="pay-search" class="field__label">Name, phone, plot or house number, or contract number</label>
          <div class="search__row">
            <input id="pay-search" v-model="query" class="bj-input search__input" type="search" autocomplete="off" placeholder="e.g. H-112 or 063…" />
            <button type="submit" class="bj-btn bj-btn--primary" :disabled="searching">{{ searching ? 'Searching…' : 'Search' }}</button>
          </div>
          <p v-if="searchError" class="field__error" role="alert">{{ searchError }}</p>
          <p v-else-if="results && !results.length" class="bj-muted">No agreement you can open matches “{{ query }}”.</p>
          <ul v-if="results?.length" class="pick">
            <li v-for="row in results" :key="row.agreement_doctype + row.agreement">
              <button type="button" class="pick__item" @click="chooseAgreement(row)">
                <strong>{{ agreementLine(row) }}</strong>
                <span class="bj-small">{{ [row.customer_name || row.customer, row.status].filter(Boolean).join(' · ') }}</span>
              </button>
            </li>
          </ul>
        </form>
      </section>

      <!-- Step 2 -->
      <section v-if="agreement" class="page__card step">
        <h2 class="step__title"><span class="step__no">2</span>Installment the customer is paying</h2>
        <p v-if="termsError" class="field__error" role="alert">{{ termsError }}</p>
        <div v-else-if="!terms" class="bj-loading" role="status"><LoadingIndicator /><span>Loading installments…</span></div>
        <p v-else-if="terms.available === false" class="bj-note">
          <span class="lucide-info" aria-hidden="true" /><span>A payment cannot be taken for this agreement yet. {{ terms.reason }}</span>
        </p>
        <p v-else-if="!terms.terms.length" class="bj-muted">Nothing is outstanding on this agreement's invoices.</p>
        <fieldset v-else class="terms">
          <legend class="bj-label">Installment</legend>
          <label v-for="row in terms.terms" :key="termKey(row)" class="term" :class="{ 'term--on': termChoice === termKey(row) }">
            <input type="radio" name="term" :value="termKey(row)" :checked="termChoice === termKey(row)" @change="pickTerm(row)" />
            <span class="term__text">
              <strong>{{ row.payment_term || 'Installment' }} · due {{ dateText(row.due_date) }}</strong>
              <span class="bj-small">Still owed {{ money(row.outstanding, terms.currency) }} · invoice {{ row.sales_invoice }}</span>
            </span>
          </label>
        </fieldset>
        <p v-if="errors.term" class="field__error">{{ errors.term }}</p>
      </section>

      <!-- Step 3 -->
      <form v-if="term" class="page__card step" novalidate @submit.prevent="send">
        <h2 class="step__title"><span class="step__no">3</span>Payment</h2>
        <div class="fields">
          <div class="field">
            <label for="pay-amount" class="field__label">Amount ({{ terms.currency }})</label>
            <input id="pay-amount" v-model="form.amount" class="bj-input" inputmode="decimal" autocomplete="off" :aria-invalid="Boolean(errors.amount)" />
            <span class="bj-small">Up to {{ money(term.outstanding, terms.currency) }}</span>
            <p v-if="errors.amount" class="field__error">{{ errors.amount }}</p>
          </div>
          <div class="field">
            <label for="pay-method" class="field__label">How the customer paid</label>
            <select id="pay-method" v-model="form.mode_of_payment" class="bj-select" :aria-invalid="Boolean(errors.mode_of_payment)">
              <option value="" disabled>Choose…</option>
              <option v-for="method in methods" :key="method" :value="method">{{ method }}</option>
            </select>
            <p v-if="errors.mode_of_payment" class="field__error">{{ errors.mode_of_payment }}</p>
          </div>
          <div class="field">
            <label for="pay-ref" class="field__label">Payer reference <span class="bj-small">(transaction or slip number)</span></label>
            <input id="pay-ref" v-model="form.payer_reference" class="bj-input" autocomplete="off" />
          </div>
          <div class="field">
            <label for="pay-date" class="field__label">Date received</label>
            <input id="pay-date" v-model="form.received_on" class="bj-input" type="date" :max="today" :aria-invalid="Boolean(errors.received_on)" />
            <p v-if="errors.received_on" class="field__error">{{ errors.received_on }}</p>
          </div>
          <div class="field field--wide">
            <label for="pay-evidence" class="field__label">Evidence <span class="bj-small">(photo, screenshot or PDF; only staff who can open the agreement see it)</span></label>
            <input id="pay-evidence" class="file" type="file" :accept="EVIDENCE_ACCEPT" capture="environment" @change="onFile" />
            <span v-if="form.evidence" class="bj-small">{{ form.evidence.name }}{{ uploaded ? ' · uploaded' : '' }}</span>
            <span v-else-if="existingEvidence" class="bj-small">Evidence already attached. Choose a file only to replace it.</span>
            <p v-if="errors.evidence" class="field__error">{{ errors.evidence }}</p>
          </div>
        </div>
        <p v-if="sendError" class="send-error" role="alert"><span class="lucide-triangle-alert" aria-hidden="true" /><span>{{ sendError }}</span></p>
        <div class="actions">
          <button type="submit" class="bj-btn bj-btn--primary" :disabled="sending">
            {{ sending ? 'Sending…' : editing ? 'Save and send to Finance' : 'Send to Finance' }}
          </button>
          <RouterLink class="bj-btn" :to="editing ? paymentRoute(editing) : { name: 'payments' }">Cancel</RouterLink>
        </div>
      </form>
    </template>
  </section>
</template>

<style scoped>
.pay {
  max-width: 760px;
}
.step {
  margin-top: 16px;
  padding: 16px;
}
.step__title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 12px;
  font-size: 16px;
}
.step__no {
  display: inline-grid;
  place-items: center;
  width: 26px;
  height: 26px;
  font-size: 13px;
  color: var(--bj-card);
  background: var(--bj-terracotta);
  border-radius: 50%;
}
.chosen {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.chosen > div,
.pick__item,
.term__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow-wrap: anywhere;
}
.search__row {
  display: flex;
  gap: 8px;
}
.search__input {
  flex: 1;
  width: auto;
  min-width: 0;
}
.field__label {
  display: block;
  margin-bottom: 4px;
  font-size: 13px;
  font-weight: 500;
}
.field__error {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--bj-state-blocked);
}
.pick {
  margin: 12px 0 0;
  padding: 0;
  list-style: none;
  border: 1px solid var(--bj-line);
  border-radius: 8px;
}
.pick li + li {
  border-top: 1px solid var(--bj-line);
}
.pick__item {
  width: 100%;
  min-height: 44px;
  padding: 10px 12px;
  font: inherit;
  font-size: 14px;
  text-align: left;
  color: var(--bj-ink);
  background: none;
  border: 0;
  cursor: pointer;
}
.pick__item:hover {
  background: var(--bj-terracotta-tint);
}
.terms {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  border: 0;
}
.term {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 44px;
  padding: 10px 12px;
  font-size: 14px;
  border: 1px solid var(--bj-line);
  border-radius: 8px;
  cursor: pointer;
}
.term input {
  flex: none;
  width: 20px;
  height: 20px;
  color: var(--bj-terracotta);
  accent-color: var(--bj-terracotta);
}
.term--on {
  background: var(--bj-terracotta-tint);
  border-color: var(--bj-terracotta);
}
.fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 16px;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.field .bj-input,
.field .bj-select {
  width: 100%;
}
.field--wide {
  grid-column: 1 / -1;
}
.file {
  min-height: 44px;
  font: inherit;
  font-size: 14px;
}
.send-error {
  display: flex;
  gap: 8px;
  margin: 16px 0 0;
  padding: 12px 14px;
  font-size: 13px;
  color: var(--bj-state-blocked);
  background: var(--bj-state-blocked-tint);
  border-radius: 8px;
}
.send-error > span:first-child {
  flex: none;
  width: 16px;
  height: 16px;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
}
</style>
