<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import Card from './Card.vue'
import { useWidth } from './useWidth'
import { CITIES, OUTLINE, project, tone } from '../charts'
import { linkTo } from '../link'
import { COMPACT_PINS, shownItems } from '../compact'
import somalilandInfographic from '../../assets/somaliland-infographic.png'

const INFOGRAPHIC_WIDTH = 1627
const INFOGRAPHIC_HEIGHT = 967

const props = defineProps({ widget: { type: Object, required: true } })
const router = useRouter()
const { el, width } = useWidth(360)
const height = computed(() => props.widget.illustrated
  ? width.value * INFOGRAPHIC_HEIGHT / INFOGRAPHIC_WIDTH
  : Math.round(width.value * 0.6))
const outline = computed(() => OUTLINE.map((p) => project(p, width.value, height.value).map((v) => v.toFixed(1)).join(',')).join(' '))
const cities = computed(() => Object.entries(CITIES).map(([name, ll]) => ({ name, xy: project(ll, width.value, height.value) })))

// Anchor the approximate projection at Hargeisa and scale it to the illustrated cities.
function projectSite([lat, lon]) {
  if (!props.widget.illustrated) return project([lon, lat], width.value, height.value)
  const [hargeisaLon, hargeisaLat] = CITIES.Hargeisa
  const scale = width.value / INFOGRAPHIC_WIDTH
  const x = 379 + (lon - hargeisaLon) * 238
  const y = 503 - (lat - hargeisaLat) * 227
  return [x * scale, y * scale]
}

// Jobs at the same point fan out so each pin stays clickable.
const pins = computed(() => {
  const seen = {}
  return props.widget.pins.map((pin) => {
    const key = pin.point.join(',')
    const i = (seen[key] = (seen[key] ?? -1) + 1)
    const [x, y] = projectSite(pin.point)
    const angle = i * 2.1
    const r = i ? 9 + i * 3 : 0
    return { ...pin, x: x + Math.cos(angle) * r, y: y + Math.sin(angle) * r }
  })
})
const open = (pin) => pin.to && router.push(linkTo(pin.to))
// UX-15: the record list under the map shows its first rows and a "Show all" button, not a scroll area.
const expanded = ref(false)
const listed = computed(() => shownItems(props.widget.pins, props.widget.compact, expanded.value, COMPACT_PINS))
</script>

<template>
  <Card :title="widget.title" :note="widget.illustrated ? 'Approximate site locations' : 'Schematic map of Somaliland'">
    <div ref="el" class="map">
      <svg :width="width" :height="height" :viewBox="`0 0 ${width} ${height}`" role="img" :aria-label="widget.title">
        <image v-if="widget.illustrated" :href="somalilandInfographic" :width="width" :height="height" />
        <template v-else>
          <rect :width="width" :height="height" class="sea" rx="8" />
          <polygon :points="outline" class="land" />
          <g v-for="c in cities" :key="c.name" class="city">
            <circle :cx="c.xy[0]" :cy="c.xy[1]" r="1.8" />
            <text :x="c.xy[0] + 5" :y="c.xy[1] - 5">{{ c.name }}</text>
          </g>
        </template>
        <g v-for="pin in pins" :key="pin.label" class="pin" @click="open(pin)">
          <circle :cx="pin.x" :cy="pin.y" r="11" :fill="tone(pin.tone)" opacity="0.22" />
          <circle :cx="pin.x" :cy="pin.y" r="6" :fill="tone(pin.tone)" stroke="#fff" stroke-width="2" />
          <title>{{ pin.label }} · {{ pin.sub }}</title>
        </g>
      </svg>
    </div>
    <p v-if="!widget.pins.length && widget.empty" class="empty">{{ widget.empty }}</p>
    <ul class="pins" aria-label="Job site records">
      <li v-for="pin in listed" :key="pin.label">
        <RouterLink :to="linkTo(pin.to) ?? ''"><i :style="{ background: tone(pin.tone) }" /><span>{{ pin.label }}</span><small>{{ pin.sub }}</small></RouterLink>
      </li>
    </ul>
    <button v-if="widget.compact && (listed.length < widget.pins.length || expanded)" type="button" class="more" :aria-expanded="expanded" @click="expanded = !expanded">
      {{ expanded ? 'Show fewer' : `Show all ${widget.pins.length} sites` }}
    </button>
  </Card>
</template>

<style scoped>
.map { width: 100%; }
.empty { margin: 8px 0 0; font-size: 13px; color: var(--bj-muted); }
svg { display: block; }
.sea { fill: var(--bj-map-sea); }
.land { fill: var(--bj-map-land); stroke: var(--bj-map-border); stroke-width: 1.2; stroke-linejoin: round; }
.city circle { fill: var(--bj-muted); }
.city text { font-size: 10px; fill: var(--bj-muted); }
.pin { cursor: pointer; }
.pins { margin: 8px 0 0; padding: 0; list-style: none; display: grid; gap: 1px; }
.pins a { display: grid; grid-template-columns: 10px 1fr auto; gap: 8px; align-items: center; padding: 3px 6px; border-radius: 6px; font-size: 12.5px; color: var(--bj-ink); text-decoration: none; }
.pins a:hover { background: var(--bj-ground); }
.pins i { width: 10px; height: 10px; border-radius: 50%; }
.pins span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pins small { color: var(--bj-muted); white-space: nowrap; }
.more { margin-top: 8px; padding: 6px 10px; border: 1px solid var(--bj-line); border-radius: 8px; background: var(--bj-card); color: var(--bj-terracotta); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
.more:hover { background: var(--bj-terracotta-tint); }
@media (max-width: 640px) { .pins a, .more { min-height: 44px; } .more { width: 100%; } }
</style>

