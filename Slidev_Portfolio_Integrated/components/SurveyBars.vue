<script setup lang="ts">
defineProps<{ title:string; values:[string,number][] }>()
</script>
<template>
  <div class="survey">
    <h3>{{title}}</h3>
    <div class="stat" v-for="[key,v] of values" :key="key">
      <span>{{key}}</span><div><i :style="{width:v+'%'}"/></div><b>{{v}}%</b>
    </div>
  </div>
</template>
<style scoped>
.survey h3{padding-bottom:15px;border-bottom:2px solid var(--ink);margin-bottom:15px}
.stat{display:grid;grid-template-columns:124px 1fr 72px;align-items:center;gap:11px;height:47px;font-size:18px}
.stat b{text-align:right;font-variant-numeric:tabular-nums}
.stat div{background:#edf2f7}
.stat i{display:block;height:16px;background:#7298bd}
.stat:nth-child(2) i{background:var(--green)}
</style>
