<script setup lang="ts">
import profile from '../config/profile'
</script>
<template>
  <div class="contact">
    <strong>{{ profile.name }}</strong>
    <div v-if="profile.email"><span>이메일</span><a :href="'mailto:' + profile.email">{{ profile.email }}</a></div>
    <div v-if="profile.phone"><span>연락처</span><a :href="'tel:' + profile.phone">{{ profile.phone }}</a></div>
  </div>
</template>
<style scoped>
.contact{border-top:1px solid var(--rule);padding-top:20px;max-width:555px}
.contact strong{display:block;font-size:30px;margin-bottom:8px}
.contact div{display:flex;align-items:baseline;line-height:1.8;letter-spacing:0}
.contact span{width:84px;font-size:16px;color:var(--mint);font-weight:700}
.contact a{color:inherit}
</style>
