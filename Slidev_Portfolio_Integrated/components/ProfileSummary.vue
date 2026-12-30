<script setup lang="ts">
import profile from '../config/profile'
const { awards } = profile
</script>
<template>
  <div class="bio">
    <div class="person">
      <img src="/portrait.png" alt="이태호 프로필 사진"/>
      <div>
        <h2>{{ profile.name }}</h2>
        <div class="eyebrow">{{ profile.role }}</div>
        <a v-if="profile.email" :href="'mailto:'+profile.email">{{profile.email}}</a>
        <a v-if="profile.phone" :href="'tel:'+profile.phone">{{profile.phone}}</a>
      </div>
    </div>
    <div class="study">
      <h3>학력과 교육</h3>
      <div v-for="[period, item, detail, campus] in profile.education" :key="period" class="course">
        <div><time>{{ period }}</time><small v-if="campus">{{ campus }}</small></div>
        <div>{{ item }}<small v-if="detail">{{ detail }}</small></div>
      </div>
    </div>
    <div class="awards">
      <h3>{{ awards.summary }} <time :datetime="awards.date">{{ awards.date.replaceAll('-', '.') }}</time></h3>
      <div class="prize" v-for="prize in awards.prizes" :key="prize.title">
        <strong>{{ prize.category }} {{ prize.title }}</strong>
        <div class="source">{{ prize.source }}</div>
      </div>
    </div>
    <div class="projects">
      <h3>프로젝트</h3>
      <div><b>대표 프로젝트</b><span>{{ profile.project }} · AI 부동산 추천 서비스</span></div>
      <div><b>기타 프로젝트</b><span><a v-for="item in profile.projects" :key="item.url" :href="item.url">{{ item.name }}</a></span></div>
    </div>
  </div>
</template>
<style scoped>
.bio{display:grid;grid-template-columns:46fr 54fr;column-gap:52px;row-gap:21px;line-height:1.95;font-size:19px;margin-top:22px}
.awards h3{display:flex;align-items:center;justify-content:space-between;gap:12px}
.awards time,.prize .source{font-size:15px;font-weight:400;color:var(--muted)}
.prize{font-size:17px;line-height:1.4;padding:6px 0}
.prize strong{color:var(--ink);font-size:18px}
.bio>div:not(.person){border-top:2px solid var(--ink);padding-top:16px}
.bio h3{color:var(--green);margin-bottom:10px;font-size:21px}
.person{display:flex;align-items:center;gap:30px}
.person img{width:145px;border-radius:8px}
.person a{display:block;font-size:18px;line-height:1.75}
.eyebrow{margin-bottom:14px}
.course{line-height:1.8;display:grid;grid-template-columns:185px minmax(0,1fr);align-items:baseline}
.course time{font-size:17px;color:var(--muted);font-variant-numeric:tabular-nums}
.course small{display:block;font-size:16px;line-height:1.45;color:var(--muted);margin-bottom:5px}
.projects>div{display:grid;grid-template-columns:145px 1fr;line-height:1.7;margin-bottom:6px;font-size:18px}
.projects a{display:block;color:inherit}
.projects a:hover{text-decoration:underline}
</style>
