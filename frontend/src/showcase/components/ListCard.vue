<script setup>
import { computed, ref } from 'vue'
import Card from './Card.vue'
import { linkTo } from '../link'
import { COMPACT_ITEMS, shownItems } from '../compact'

const props = defineProps({ widget: { type: Object, required: true } })
const ICON = { red: 'lucide-octagon-alert', rose: 'lucide-octagon-alert', amber: 'lucide-triangle-alert', blue: 'lucide-info' }
// UX-15: a compact card shows its first items and a "Show all" button, never a scroll area of its own.
const expanded = ref(false)
const items = computed(() => shownItems(props.widget.items, props.widget.compact, expanded.value, COMPACT_ITEMS))
const hidden = computed(() => props.widget.items.length - items.value.length)
</script>

<template>
  <Card :title="widget.title" :note="widget.note">
    <ul class="items">
      <li v-for="item in items" :key="item.text">
        <component :is="item.to ? 'RouterLink' : 'div'" :to="linkTo(item.to) ?? undefined" class="item" :class="'item--' + item.tone">
          <span class="item__icon" :class="ICON[item.tone]" aria-hidden="true" />
          <span>{{ item.text }}</span>
          <span v-if="item.to" class="item__go lucide-chevron-right" aria-hidden="true" />
        </component>
      </li>
    </ul>
    <button v-if="widget.compact && (hidden > 0 || expanded)" type="button" class="more" :aria-expanded="expanded" @click="expanded = !expanded">
      {{ expanded ? 'Show fewer' : `Show all ${widget.items.length}` }}
    </button>
  </Card>
</template>

<style scoped>
.items { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; }
.item { display: grid; grid-template-columns: 18px 1fr 16px; gap: 10px; align-items: center; padding: 9px 10px; border-radius: 8px; border-left: 4px solid; background: var(--bj-ground); font-size: 13px; color: var(--bj-ink); text-decoration: none; }
.item:hover { background: var(--bj-terracotta-tint); }
.item__icon, .item__go { width: 16px; height: 16px; }
.item__go { color: var(--bj-muted); }
.item--rose, .item--red { border-color: var(--bj-c-rose); }
.item--rose .item__icon, .item--red .item__icon { color: var(--bj-c-rose); }
.item--amber { border-color: var(--bj-c-amber); }
.item--amber .item__icon { color: var(--bj-c-orange); }
.item--blue { border-color: var(--bj-c-blue); }
.item--blue .item__icon { color: var(--bj-c-blue); }
.more { margin-top: 8px; padding: 6px 10px; border: 1px solid var(--bj-line); border-radius: 8px; background: var(--bj-card); color: var(--bj-terracotta); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
.more:hover { background: var(--bj-terracotta-tint); }
@media (max-width: 640px) { .item, .more { min-height: 44px; } .more { width: 100%; } }
</style>
