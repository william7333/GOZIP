<script setup lang="ts">
import metrics from '../config/metrics.json'
const rate=(v:number,n:number)=>(100*v/n).toFixed(2)+'%'
</script>
<template>
  <table class="metrics">
    <thead><tr><th>수정 단계</th><th>TSR</th><th>JGA</th></tr></thead>
    <tbody><tr v-for="r in metrics.dialogues" :key="r.label">
      <td>{{ r.label }}</td><td>{{ rate(r.success,metrics.cases) }}<small>{{ r.success }} / {{ metrics.cases }}건</small></td><td>{{ rate(r.exact,metrics.turns) }}<small>{{ r.exact }} / {{ metrics.turns }}턴</small></td>
    </tr></tbody>
  </table>
</template>
<style scoped>
.metrics tr:last-child td{background:#ddf7ed;color:#006453;font-weight:750}
.metrics td,.metrics th{padding:14px 12px;text-align:right;font-variant-numeric:tabular-nums}
.metrics td:first-child,.metrics th:first-child{text-align:left}
.metrics{margin-top:15px}
.metrics td{padding:9px 12px;font-weight:700}
.metrics td:first-child{font-weight:500}
.metrics small{display:block;color:var(--muted);font-size:15px;font-weight:400}
</style>
