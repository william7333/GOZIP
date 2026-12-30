<script setup lang="ts">
import m from '../config/metrics.json'
</script>
<template><BarChart :rows="m.preferences" percent /></template>
