<script setup lang="ts">
const stages=[
  {title:'Next.js',text:'질문 입력 · 추천 카드'},
  {title:'Django API',text:'요청 처리 · 세션 구분'},
  {title:'LangGraph',text:'조건 추출 · 대화 상태 갱신'},
  {title:'Redis',text:'이전 조건과 추천 내역 저장'}
]
const search=[
  {title:'Neo4j',text:'역과 공원까지 직선거리를 계산해 대상 매물을 좁힙니다.',tag:'거리 조건이 있을 때'},
  {title:'Elasticsearch',text:'키워드와 원문을 검색하고, 취향이 있으면 벡터 검색도 실행합니다.',tag:'BM25 + kNN'},
  {title:'가중 RRF',text:'각 검색에서 높은 순위에 오른 매물에 가중치를 부여해 후보를 합칩니다.',tag:'후보 순위 통합'},
  {title:'PostgreSQL',text:'필수 조건을 확인하고 요청한 취향을 뒷받침하는 원문을 찾아 재정렬합니다.',tag:'근거 검증'}
]
</script>
<template>
  <div class="flow">
    <div class="strip">
      <section v-for="(item,i) in stages" :key="item.title" :class="{accent:i===2}">
        <b>{{ item.title }}</b><span>{{ item.text }}</span>
        <i v-if="i!==3">{{ i===2?'↔':'→' }}</i>
      </section>
    </div>
    <div class="bridge"><span>LangGraph의 일반 매물 추천 경로</span></div>
    <div class="strip lower">
      <section v-for="(item,i) in search" :key="item.title">
        <em>0{{ i+1 }} &nbsp; {{ item.tag }}</em><b>{{ item.title }}</b><span>{{ item.text }}</span>
        <i v-if="i!==3">→</i>
      </section>
    </div>
    <div class="return"><strong>답변 생성</strong> 선택한 매물 최대 3건의 가격·상세 링크와 선호 근거를 조합해 대화창에 표시합니다.</div>
  </div>
</template>
<style scoped>
.flow{margin-top:21px}
.strip{display:grid;grid-template-columns:repeat(4,1fr);gap:38px}
.strip section{position:relative;padding:16px 18px;border:1.5px solid #d6dfea;background:white}
.strip b,.strip span{display:block}
.strip b{font-size:22px}
.strip span{font-size:16.5px;color:var(--muted);margin-top:5px;line-height:1.52}
.strip .accent{background:var(--ink);color:white;border-color:var(--ink)}
.strip .accent span{color:#bfcee3}
.strip i{position:absolute;right:-33px;top:calc(50% - 17px);font-size:24px;color:var(--green);font-style:normal}
.bridge{height:48px;display:flex;align-items:center;font-size:16px;color:var(--green);font-weight:700}
.bridge:after{content:"";height:1px;background:#91caba;flex:1;margin-left:16px}
.lower section{background:var(--wash);border:0;border-top:3px solid var(--green);min-height:178px}
.lower em{display:block;color:var(--green);font-style:normal;font-weight:700;font-size:15px;margin-bottom:10px}
.return{margin-top:17px;background:#e2f7ef;font-size:18px;padding:15px 20px}
.return strong{margin-right:22px;color:var(--green)}
</style>
