<script setup lang="ts">
import profile from '../config/profile'

defineProps<{ closing?: boolean }>()

const layers = [4, 7, 9, 6, 3].map((count, i) =>
  Array.from({ length: count }, (_, j) => ({
    x: 42 + i * 99, y: 240 + (j - (count - 1) / 2) * 50,
  }))
)
const path = [1, 4, 3, 2, 1].map((j, i) => layers[i][j])
</script>

<template>
  <div class="folio night">
    <header class="rail">
      <span class="brand"><b></b>{{ profile.role }}</span>
      <span class="chapter">{{ closing ? 'CONTACT' : 'PORTFOLIO' }}</span>
      <span class="folio-index"><SlideCurrentNo /> &nbsp; / &nbsp; <SlidesTotal /></span>
    </header>
    <main class="intro" :class="{ farewell: closing }">
      <div>
        <slot />
        <template v-if="!closing">
          <h2>{{ profile.name }}</h2>
          <div v-for="skill in profile.skills" :key="skill" class="skill">{{ skill }}</div>
        </template>
      </div>
      <svg viewBox="0 0 480 480" aria-hidden="true">
        <g v-for="(layer, i) in layers.slice(0, -1)" :key="i" stroke="#547998" stroke-opacity=".44">
          <g v-for="a in layer" :key="a.y">
            <line v-for="b in layers[i+1]" :key="b.y" :x1="a.x" :y1="a.y" :x2="b.x" :y2="b.y" />
          </g>
        </g>
        <circle v-for="p in layers.flat()" :key="p.x+'-'+p.y" :cx="p.x" :cy="p.y" r="5" fill="#92aec5" />
        <polyline :points="path.map(p => p.x+','+p.y).join(' ')" fill="none" stroke="var(--mint)" stroke-width="3" />
        <g v-for="p in path" :key="p.x" fill="var(--mint)">
          <circle :cx="p.x" :cy="p.y" r="17" opacity=".15" />
          <circle :cx="p.x" :cy="p.y" r="8" />
        </g>
      </svg>
    </main>
    <footer class="rail">
      <span v-if="closing">읽어 주셔서 감사합니다.</span>
      <a v-else-if="profile.email" :href="'mailto:'+profile.email">{{ profile.email }}</a>
      <a v-if="profile.github" :href="profile.github">{{ profile.github }}</a>
    </footer>
  </div>
</template>

<style scoped>
.intro{display:grid;grid-template-columns:1fr 480px;align-items:center}
.intro :deep(h1){font-size:61px;line-height:1.25}
.intro h2{margin:52px 0 18px;font-size:38px}
.skill{display:flex;align-items:center;gap:16px;font-size:22px;color:#dbe7f2;line-height:1.95}
.skill::before{content:'';width:16px;height:2px;background:var(--mint)}
.rail a{font-size:17px;color:inherit;letter-spacing:0}
.farewell :deep(h1){font-size:46px;line-height:1.4}
.farewell :deep(p){max-width:555px;margin:22px 0 32px;color:#c0ccda}
</style>
