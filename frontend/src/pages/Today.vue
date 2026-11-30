<script setup>
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { apiGet } from '../api'
import { company } from '../company'
import CompanyPicker from '../components/CompanyPicker.vue'
import StatePanel from '../components/StatePanel.vue'
import { dateText, deskLink } from '../format'
import { RECORDS, recordRoute } from '../records'
import { METHOD, countText, orderPanels, summaryText } from '../today'

// Today (docs/TODAY-PAGE_v0.1.md): a short, read-only list of what this person should do today.
// The server sends only what the user's roles may read; this page shows it and links onwards.
const data = ref(null)
const error = ref('')
const loading = ref(false)
let generation = 0

const panels = computed(() => orderPanels(data.value?.panels))

async function load() {
  const id = ++generation
  loading.value = true
  error.value = ''
  try {
    const body = await apiGet(METHOD, { company: company.value || undefined })
    if (id === generation) data.value = body.message
  } catch (e) {
    if (id === generation) error.value = e.message
  } finally {
    if (id === generation) loading.value = false
  }
}

/** A task's record: its Berjaya page when there is one, else its Desk form. */
function taskLink(task) {
  if (!task.reference_type || !task.reference_name) return null
  const key = Object.keys(RECORDS).find((name) => RECORDS[name].doctype === task.reference_type)
  return key ? { to: recordRoute(key, task.reference_name) } : { href: deskLink(task.reference_type, task.reference_name) }
}

watch(company, load, { immediate: true })
</script>

<template>
  <section class="page today">
    <header class="bj-head">
      <div>
        <h1 class="page__title">Today</h1>
        <p class="bj-sub" aria-live="polite">
          <template v-if="data">{{ dateText(data.date) }} · {{ summaryText(panels) }}</template>
          <template v-else>&nbsp;</template>
        </p>
      </div>
      <div class="bj-toolbar">
        <CompanyPicker />
        <button type="button" class="bj-btn" :disabled="loading" @click="load">Refresh</button>
      </div>
    </header>

    <StatePanel v-if="error" icon="lucide-circle-alert" title="Today could not be loaded" :message="error" tone="blocked">
      <button type="button" class="bj-btn" @click="load">Try again</button>
    </StatePanel>
    <StatePanel v-else-if="!data" icon="lucide-loader" title="Loading your list…" />
    <StatePanel
      v-else-if="!panels.length"
      icon="lucide-circle-check-big"
      title="Nothing on your list"
      message="Your role has no tasks, approvals or follow-ups to show here."
    />

    <div v-else class="today__grid" :aria-busy="loading">
      <section v-for="panel in panels" :key="panel.key" class="bj-card today__panel" :aria-labelledby="`today-${panel.key}`">
        <h2 :id="`today-${panel.key}`" class="today__title">
          <span class="today__icon" :class="panel.icon" aria-hidden="true" />{{ panel.title }}
        </h2>
        <p v-if="panel.summary" class="today__summary">{{ panel.summary }}</p>

        <ul v-if="panel.items.length" class="today__items">
          <li v-for="item in panel.items" :key="item.key">
            <component
              :is="item.link.to ? RouterLink : 'a'"
              v-bind="item.link.to ? { to: item.link.to } : { href: item.link.href }"
              class="today__item"
              :class="{ 'today__item--quiet': item.count === 0 }"
            >
              <span class="today__text">
                <strong>{{ item.label }}</strong>
                <small v-if="item.hint">{{ item.hint }}</small>
              </span>
              <span class="today__count" :aria-label="`${item.count} ${item.label}`">{{ countText(item.count) }}</span>
            </component>
          </li>
        </ul>

        <template v-if="panel.tasks && panel.tasks.length">
          <h3 class="today__sub">Next tasks</h3>
          <ul class="today__tasks">
            <li v-for="task in panel.tasks" :key="task.name" class="today__task">
              <p>{{ task.description || 'No description' }}</p>
              <p class="bj-muted">{{ task.date ? `Due ${dateText(task.date)}` : 'No due date' }}<template v-if="task.priority"> · {{ task.priority }}</template></p>
              <template v-if="taskLink(task)">
                <RouterLink v-if="taskLink(task).to" class="today__open" :to="taskLink(task).to">Open {{ task.reference_name }}</RouterLink>
                <a v-else class="today__open" :href="taskLink(task).href">Open {{ task.reference_name }}</a>
              </template>
            </li>
          </ul>
        </template>

        <template v-if="panel.links.length">
          <h3 class="today__sub">Reports</h3>
          <div class="today__links">
            <template v-for="link in panel.links" :key="link.key">
              <RouterLink v-if="link.link.to" class="bj-btn" :to="link.link.to">{{ link.label }}</RouterLink>
              <a v-else class="bj-btn" :href="link.link.href">{{ link.label }}</a>
            </template>
          </div>
        </template>
      </section>
    </div>
  </section>
</template>

<style scoped>
.today__grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr));
  gap: 16px;
  align-items: start;
}
.today__panel {
  display: grid;
  gap: 10px;
  min-width: 0;
}
.today__title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-family: var(--bj-font-heading);
  font-size: 18px;
  color: var(--bj-ink);
}
.today__icon {
  width: 20px;
  height: 20px;
  color: var(--bj-terracotta);
}
.today__summary {
  margin: 0;
  color: var(--bj-muted);
  font-size: 14px;
}
.today__items,
.today__tasks {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 6px;
}
.today__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 44px;
  padding: 8px 12px;
  border: 1px solid var(--bj-line);
  border-radius: 8px;
  color: var(--bj-ink);
  text-decoration: none;
}
.today__item:hover,
.today__item:focus-visible {
  border-color: var(--bj-terracotta);
  background: var(--bj-terracotta-tint);
}
.today__text {
  display: grid;
  gap: 2px;
  min-width: 0;
  overflow-wrap: anywhere;
}
.today__text strong {
  font-weight: 600;
  font-size: 15px;
}
.today__text small {
  color: var(--bj-muted);
  font-size: 13px;
}
.today__count {
  flex: none;
  min-width: 44px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--bj-terracotta);
  color: #fff;
  font-weight: 700;
  text-align: center;
}
.today__item--quiet .today__count {
  background: var(--bj-ground);
  color: var(--bj-muted);
  font-weight: 500;
}
.today__sub {
  margin: 8px 0 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--bj-muted);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.today__task {
  display: grid;
  gap: 2px;
  padding: 8px 0;
  border-top: 1px solid var(--bj-line);
  overflow-wrap: anywhere;
}
.today__task p {
  margin: 0;
}
.today__open {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  color: var(--bj-terracotta);
  font-weight: 600;
  text-decoration: none;
}
.today__links {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.today__links .bj-btn {
  min-height: 44px;
}
@media (max-width: 600px) {
  .today__links .bj-btn {
    flex: 1 1 100%;
    justify-content: center;
  }
}
</style>
