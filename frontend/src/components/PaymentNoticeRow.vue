<script setup>
import { noticeLine, paymentRoute, statusOf, waitingText } from '../payments'

// One payment notice as a single tappable line: plot · contract · buyer · amount · method · day,
// with its status chip beside it.
defineProps({ row: { type: Object, required: true } })
</script>

<template>
  <RouterLink class="notice" :to="paymentRoute(row.name)">
    <span class="notice__line">{{ noticeLine(row, { status: false }) }}</span>
    <span class="notice__tags">
      <span class="bj-chip" :class="'bj-chip--' + statusOf(row.status).tone">{{ statusOf(row.status).text }}</span>
      <span v-if="row.needs_attention && waitingText(row.waiting_business_days)" class="notice__wait">
        <span class="lucide-clock" aria-hidden="true" />{{ waitingText(row.waiting_business_days) }}
      </span>
      <span v-else-if="row.needs_attention" class="notice__wait"><span class="lucide-clock" aria-hidden="true" />Waiting</span>
    </span>
    <span class="lucide-chevron-right notice__go" aria-hidden="true" />
  </RouterLink>
</template>

<style scoped>
.notice {
  display: grid;
  grid-template-columns: 1fr auto 16px;
  align-items: center;
  gap: 8px 12px;
  min-height: 44px;
  padding: 12px 16px;
  color: var(--bj-ink);
  text-decoration: none;
  border-bottom: 1px solid var(--bj-line);
}
.notice:hover {
  background: var(--bj-terracotta-tint);
}
.notice__line {
  font-size: 14px;
  overflow-wrap: anywhere;
}
.notice__tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}
.notice__wait {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  font-size: 12px;
  font-weight: 500;
  color: var(--bj-chip-amber-ink);
  background: var(--bj-chip-amber-bg);
  border-radius: 999px;
  white-space: nowrap;
}
.notice__wait > span {
  width: 12px;
  height: 12px;
}
.notice__go {
  width: 16px;
  height: 16px;
  color: var(--bj-muted);
}
@media (max-width: 640px) {
  .notice {
    grid-template-columns: 1fr 16px;
  }
  .notice__tags {
    grid-column: 1;
    grid-row: 2;
  }
  .notice__go {
    grid-row: 1 / span 2;
    grid-column: 2;
  }
}
</style>
