<script setup lang="ts">
const routes = [
  ['사용자 요청', 'Next.js 화면', 'Django API', 'RAG 서버', '추천 답변'],
  ['데이터 준비', '매물 수집', '요약·태그 생성', 'Indexing', '벡터 추가'],
]
</script>
<template>
  <div class="routes">
    <div v-for="[title, ...steps] in routes" :key="title" class="route">
      <strong>{{ title }}</strong>
      <span v-for="step in steps" :key="step">{{ step }}</span>
    </div>
  </div>
</template>
<style scoped>
.routes{margin-top:42px;border-top:1px solid var(--rule)}
.route{display:grid;grid-template-columns:155px repeat(4,1fr);gap:42px;align-items:center;border-bottom:1px solid var(--rule);padding:24px 0}
.route span{position:relative;text-align:center;padding:17px 0;font-weight:700;background:var(--ink);color:white}
.route:last-child span{background:#e2f7ef;color:#075846}
.route span:not(:last-child)::after{content:'→';position:absolute;right:-31px;color:var(--green)}
</style>
