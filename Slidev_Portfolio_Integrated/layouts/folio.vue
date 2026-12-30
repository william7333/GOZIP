<script setup lang="ts">
import profile from '../config/profile'
defineProps<{ showProject?: boolean; section?: string; dark?: boolean; note?: string }>()
</script>

<template>
  <div class="folio" :class="{ night: dark }">
    <header class="rail">
      <span class="brand"><b></b>{{ profile.role }}</span>
      <span class="chapter">{{ section }}</span>
      <span class="folio-index"><SlideCurrentNo />  &nbsp; / &nbsp; <SlidesTotal /></span>
    </header>
    <main class="content"><slot /></main>
    <footer class="rail">
      <span>{{ note }}</span>
      <span v-if="showProject" class="wordmark">{{ profile.project }}</span>
    </footer>
  </div>
</template>
