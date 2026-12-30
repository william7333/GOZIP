<template>
  <div class="decision">
    <strong>지역과 거래 유형이 모두 있는가?</strong>
    <div class="branches">
      <div><b>조건 부족 ↓</b>이전 조건 저장<br>추가 질문 후 입력 대기</div>
      <div><b>조건 충족 ↓</b>기존 조건과 새 답변 통합<br>검색 경로 선택</div>
    </div>
    <div class="resume">“전세로요” → 거래 유형을 채워 검색 재개</div>
    <strong>독산역 근처 · 원룸 · 깔끔함 · <em>전세</em></strong>
  </div>
</template>
<style scoped>
.decision{text-align:center;line-height:1.7}
.decision strong{display:block;padding:17px 0;background:var(--ink);color:white;border-radius:6px}
.decision em{font-style:normal;color:var(--mint)}
.branches{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:20px 0}
.branches div{background:var(--wash);padding:20px 0;font-size:18px}
.branches b{display:block;color:var(--green);margin-bottom:8px}
.resume{padding:12px;background:#e2f7ef;color:#075846;font-size:18px;margin-bottom:14px}
</style>
