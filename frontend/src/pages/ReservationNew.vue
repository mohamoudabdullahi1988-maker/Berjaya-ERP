<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { LoadingIndicator } from 'frappe-ui'

import { ApiError, apiPost } from '../api'
import { canReserve } from '../boot'
import { company } from '../company'
import CompanyPicker from '../components/CompanyPicker.vue'
import SectionTabs from '../components/SectionTabs.vue'
import StatePanel from '../components/StatePanel.vue'
import { useList } from '../list'
import { detailRoute, listRoute, RECORDS } from '../records'

// G53: Berjaya creates a reservation through the same guarded service the unit page uses.
// The DocType itself stays service-only: no direct create or edit form is exposed.
const route = useRoute()
const router = useRouter()
const key = route.meta.list
const config = RECORDS[key]
const allowed = canReserve(key)

const units = useList('Sidra Unit', {
  fields: ['name', 'unit_code', 'scheme', 'company', 'status', 'cash_price'],
  filters: () => ({ status: 'Available', ...(company.value ? { company: company.value } : {}) }),
  orderBy: 'unit_code asc',
  pageSize: 100,
})
const customers = useList('Customer', {
  fields: ['name', 'customer_name', 'mobile_no'],
  orderBy: 'customer_name asc',
  pageSize: 100,
})

watch(company, () => units.reload(), { immediate: true })
onMounted(() => {
  if (allowed) customers.reload()
})

const unitSearch = ref('')
const customerSearch = ref('')
const unitRows = computed(() => {
  const term = unitSearch.value.trim().toLowerCase()
  return units.rows.value.filter((row) => !term || (row.unit_code || row.name).toLowerCase().includes(term) || String(row.scheme || '').toLowerCase().includes(term))
})
const customerRows = computed(() => {
  const term = customerSearch.value.trim().toLowerCase()
  return customers.rows.value.filter((row) => !term || (row.customer_name || row.name).toLowerCase().includes(term) || String(row.mobile_no || '').toLowerCase().includes(term))
})

const form = reactive({ unit_name: '', customer: '', days: '7' })
const errors = ref({})
const saveError = ref('')
const saving = ref(false)

for (const field of ['unit_name', 'customer', 'days']) {
  watch(() => form[field], () => {
    if (errors.value[field]) errors.value = { ...errors.value, [field]: '' }
    saveError.value = ''
  })
}

function validate() {
  const found = {}
  if (!form.unit_name) found.unit_name = 'Choose an available unit.'
  if (!form.customer) found.customer = 'Choose a customer.'
  if (!/^[0-9]+$/.test(String(form.days)) || Number(form.days) < 1) found.days = 'Enter a whole number of days (at least 1).'
  errors.value = found
  return !Object.keys(found).length
}

async function save() {
  if (!validate() || saving.value) return
  saving.value = true
  saveError.value = ''
  try {
    const result = await apiPost('sidra_realestate.services.reservations.reserve_unit', {
      unit_name: form.unit_name,
      customer: form.customer,
      days: form.days,
    })
    await router.push({ name: detailRoute(key), params: { name: result.reservation }, query: { saved: '1' } })
  } catch (err) {
    saveError.value = err instanceof ApiError ? err.message : 'The reservation could not be made.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="page">
    <nav class="bj-crumb" aria-label="Breadcrumb">
      <RouterLink class="bj-link" :to="{ name: listRoute(key) }">{{ config.title }}</RouterLink>
      <span aria-hidden="true">/</span>
      <span>New</span>
    </nav>
    <SectionTabs :section="config.section" :current="key" />

    <div v-if="!allowed" class="page__card">
      <StatePanel icon="lucide-lock" title="Not available" message="Reservations are made by Sales staff with access to units and customers." />
    </div>

    <template v-else>
      <header class="bj-head">
        <div>
          <h1 class="page__title">New reservation</h1>
          <p class="bj-sub">Hold an available plot or house for a customer. The server locks the unit, so two people cannot reserve it at once.</p>
        </div>
        <CompanyPicker />
      </header>

      <div class="page__card">
        <form class="reserve-form" @submit.prevent="save">
          <div class="field">
            <label class="bj-label" for="reserve-unit">Unit</label>
            <input id="reserve-unit-search" v-model="unitSearch" class="bj-input" type="search" placeholder="Filter by unit code or scheme" aria-label="Filter units" />
            <select id="reserve-unit" v-model="form.unit_name" class="bj-select" :aria-invalid="!!errors.unit_name">
              <option value="">Choose an available unit</option>
              <option v-for="row in unitRows" :key="row.name" :value="row.name">{{ row.unit_code || row.name }} · {{ row.scheme || row.company || row.name }}</option>
            </select>
            <p v-if="errors.unit_name" class="field__error" role="alert">{{ errors.unit_name }}</p>
            <p v-else-if="units.error.value" class="field__error" role="alert">The available units could not be loaded.</p>
            <p v-else-if="units.loading.value && !units.rows.value.length" class="bj-sub"><LoadingIndicator /> Loading units…</p>
            <p v-else-if="!unitRows.length" class="bj-sub">No available unit matches this filter on the selected Company.</p>
          </div>

          <div class="field">
            <label class="bj-label" for="reserve-customer">Customer</label>
            <input id="reserve-customer-search" v-model="customerSearch" class="bj-input" type="search" placeholder="Filter by name or phone" aria-label="Filter customers" />
            <select id="reserve-customer" v-model="form.customer" class="bj-select" :aria-invalid="!!errors.customer">
              <option value="">Choose a customer</option>
              <option v-for="row in customerRows" :key="row.name" :value="row.name">{{ row.customer_name || row.name }}<template v-if="row.mobile_no"> · {{ row.mobile_no }}</template></option>
            </select>
            <p v-if="errors.customer" class="field__error" role="alert">{{ errors.customer }}</p>
            <p v-else-if="customers.error.value" class="field__error" role="alert">Customers could not be loaded.</p>
            <p v-else-if="customers.loading.value && !customers.rows.value.length" class="bj-sub"><LoadingIndicator /> Loading customers…</p>
            <p v-else-if="!customerRows.length" class="bj-sub">No customer matches this filter.</p>
          </div>

          <div class="field">
            <label class="bj-label" for="reserve-days">Reservation days</label>
            <input id="reserve-days" v-model="form.days" class="bj-input" type="number" min="1" step="1" inputmode="numeric" :aria-invalid="!!errors.days" />
            <p class="bj-sub">Default: 7 days. The expiry date is calculated on the server.</p>
            <p v-if="errors.days" class="field__error" role="alert">{{ errors.days }}</p>
          </div>

          <p v-if="saveError" class="field__error" role="alert">{{ saveError }}</p>

          <div class="bj-toolbar">
            <button class="bj-btn bj-btn--primary" type="submit" :disabled="saving">{{ saving ? 'Reserving…' : 'Reserve unit' }}</button>
            <RouterLink class="bj-btn" :to="{ name: listRoute(key) }">Cancel</RouterLink>
          </div>
        </form>
      </div>
    </template>
  </section>
</template>

<style scoped>
.reserve-form {
  display: grid;
  gap: 20px;
  max-width: 560px;
}
.field {
  display: grid;
  gap: 8px;
}
.field__error {
  margin: 0;
  color: var(--bj-state-blocked);
  font-size: 14px;
}
</style>
