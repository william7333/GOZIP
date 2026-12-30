<script setup lang="ts">
defineProps<{ rows: { label: string; before?: number; after: number }[]; percent?: boolean }>()
</script>
<template>
  <div class="bar-chart" :class="{ single: percent }">
    <div v-for="row in rows" :key="row.label" class="bar-group">
      <div class="bar-label">{{ row.label }}</div>
      <div class="bar-lines">
        <div v-if="row.before !== undefined" class="bar-row">
          <div class="track"><i class="prior" :style="{ width: row.before * 100 + '%' }"/></div>
          <span>{{ row.before.toFixed(3) }}</span>
        </div>
        <div class="bar-row">
          <div class="track"><i :style="{ width: row.after * 100 + '%' }"/></div>
          <strong>{{ percent ? (row.after * 100).toFixed(2) + '%' : row.after.toFixed(3) }}</strong>
        </div>
      </div>
    </div>
  </div>
</template>
<style scoped>
.bar-chart {display:grid;gap:19px;font-variant-numeric:tabular-nums}
.bar-group,.bar-row {display:flex;align-items:center}
.bar-label {flex:0 0 120px;font-size:19px;font-weight:700}
.bar-lines,.track {flex:1}
.bar-row{font-size:18px;gap:14px;line-height:1.55}
.bar-row span,.bar-row strong {width:60px;text-align:right}
.track {height:15px;background:#ecf0f5}
.track i {display:block;height:100%;background:var(--green)}
.track .prior {background:#abbace}
.single .track {height:22px;background:#324964}
.single .track i {background:var(--mint)}
.single strong {width:108px;font-size:24px}
</style>
