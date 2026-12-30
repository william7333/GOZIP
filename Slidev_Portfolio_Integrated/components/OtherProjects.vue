<script setup lang="ts">
import profile from '../config/profile'
</script>

<template>
  <div class="other-projects">
    <section v-for="project in profile.projects" :key="project.url">
      <div class="repo">
        <strong>{{ project.label }}</strong>
        <a :href="project.url" :aria-label="project.label + ' GitHub 저장소'">GitHub ↗</a>
      </div>
      <h2>{{ project.name }}</h2>
      <div class="example">“{{ project.example }}”</div>
      <h3>{{ project.focus }}</h3>
      <p>{{ project.description }}</p>
      <p>{{ project.detail }}</p>
    </section>
  </div>
</template>

<style scoped>
.other-projects{display:grid;grid-template-columns:1fr 1fr;gap:62px;margin:30px 0 26px}
section{border-top:2px solid var(--ink);padding-top:14px}
.repo{display:flex;justify-content:space-between;align-items:center;color:var(--green);font-size:18px}
.repo a{font-size:16px;border-bottom:1px solid currentColor}
.other-projects h2{font-size:26px;margin:7px 0 18px}
.example{background:var(--wash);border-left:4px solid var(--green);padding:14px 17px;font-size:19px}
.other-projects h3{font-size:21px;margin-top:22px;color:var(--green)}
.other-projects p{font-size:18px;line-height:1.65;margin-top:10px}
</style>
