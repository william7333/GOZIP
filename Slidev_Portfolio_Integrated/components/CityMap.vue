<script setup lang="ts">
// [동서 위치, 남북 위치, 층수]. 대각선 방향으로 뒤쪽 건물부터 그립니다.
const blocks = [
  [-2,-1,2],[-1,-2,3],[0,-2,1],[-2,0,3],[-1,-1,5],[1,-2,3],[-2,1,2],
  [0,-1,3],[-1,0,2],[2,-2,2],[-2,2,2],[1,-1,4],[-1,1,3],[0,0,6],
  [2,-1,1],[-1,2,1],[1,0,1],[0,1,2],[2,0,2],[0,2,3],[1,1,1],[1,2,2],[2,1,1],
]
const pos = (a:number,b:number) => 'translate('+((a-b)*65)+' '+((a+b)*34)+')'
</script>
<template>
  <svg viewBox="-330 -336 660 565" class="city" role="img" aria-label="서울의 매물 중 추천 건물을 강조한 개념 일러스트">
    <g fill="none" stroke="#31516b" stroke-width="1.4">
      <g v-for="k in 10" :key="k" :transform="pos((k-5.5),0)">
        <path d="M-260 136 L260 -136"/>
      </g>
      <g v-for="k in 10" :key="'y'+k" :transform="pos(0,(k-5.5))">
        <path d="M-260 -136 L260 136"/>
      </g>
      <path stroke="#67e7c4" stroke-dasharray="6 6" stroke-width="3" d="M-335 107L-162 17L-32 85L98 17L0 -34"/>
    </g>
    <g v-for="([a,b,n],i) in blocks" :key="i" :transform="pos(a,b)">
      <path fill="#142940" stroke="#4c6984" d="M-58 0L0 -30L58 0L0 30Z"/>
      <g :transform="'translate(0 '+(-n*21)+')'" :stroke="a||b?'#83a5c8':'#9affdf'" stroke-width="1.15" stroke-linejoin="round">
        <path :fill="a||b?'#264764':'#28b797'" :d="'M-44 0L0 23v'+(n*21)+'l-44 -23Z'"/>
        <path :fill="a||b?'#162c46':'#067a69'" :d="'M44 0L0 23v'+(n*21)+'l44 -23Z'"/>
        <path :fill="a||b?'#42678c':'#89ffdb'" d="M-44 0L0 -23L44 0L0 23Z"/>
        <g v-for="f in n" :key="f" :transform="'translate(0 '+((f-1)*21)+')'" stroke-width="5" stroke-dasharray="7 5" :stroke="a||b?'#99bddb':'#bdffea'">
          <path d="M-37 14l33 17 M37 14l-33 17" />
        </g>
      </g>
    </g>
    <ellipse cy="-129" rx="20" ry="9" fill="#075f59"/>
    <path d="M0 -147C-10 -161 -43 -193 -43 -221A43 43 0 1 1 43 -221C43 -193 10 -161 0 -147" fill="#65f1c1"/>
    <circle cy="-221" r="17" fill="#10243c"/>
  </svg>
</template>
