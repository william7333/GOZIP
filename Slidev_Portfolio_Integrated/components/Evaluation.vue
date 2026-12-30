<script setup lang="ts">
import m from '../config/metrics.json'
const r=m.ranking
const pct=(n:number)=>(n*100).toFixed(2)+'%'
const scores=[
  ['Precision@3','상위 3건의 적합률',pct(r['P@3'])],
  ['Recall@10','정답 중 상위 10건에 포함된 비율',pct(r['R@10'])],
  ['MRR@50','첫 정답 순위의 역수 평균',pct(r['MRR@50'])],
  ['nDCG@3','이상적인 순위 대비 적합도',pct(r['nDCG@3'])],
]
</script>
<template>
  <div class="eval-grid">
    <section>
      <h3>답변 품질 <small>RAGAS · 공통 38문항</small></h3>
      <div class="legend"><i/>개선 전<i/>개선 후</div>
      <BarChart :rows="m.paired" />
    </section>
    <section>
      <h3>검색 순위 <small>정답이 있는 301문항</small></h3>
      <table class="metrics"><tbody>
        <tr v-for="[key,desc,value] in scores" :key="key">
          <td><b>{{ key }}</b><div>{{ desc }}</div></td><td>{{ value }}</td>
        </tr>
      </tbody></table>
    </section>
  </div>
  <div class="finding">
    <strong>답변 관련성 {{ m.paired[0].before.toFixed(3) }} → {{ m.paired[0].after.toFixed(3) }}</strong>
    요청한 취향과 매물별 근거를 먼저 제시하고 불필요한 가격·면적 비교를 줄였습니다.
  </div>
</template>
<style scoped>
.eval-grid{display:grid;grid-template-columns:1.22fr 1fr;gap:72px;margin-top:23px}
h3{display:flex;align-items:baseline;gap:18px;border-bottom:2px solid var(--ink);padding-bottom:12px}
small{font-size:16px;color:var(--muted);font-weight:500}
.legend{display:flex;align-items:center;gap:9px;font-size:16px;color:var(--muted);margin:16px 0 18px}
.legend i{width:14px;height:14px;background:#abbace}
.legend i+i{margin-left:12px;background:var(--green)}
.metrics td{padding:7px 0;line-height:1.28}
.metrics td div{color:var(--muted);font-size:16px;margin-top:2px}
.metrics td:last-child{font-size:25px;color:var(--green);font-weight:750}
.finding{display:flex;align-items:center;gap:32px;background:#e2f7ef;color:#075846;margin-top:24px;padding:20px 24px;font-size:17px}
.finding strong{font-size:20px}
</style>
