<script setup lang="ts">
import type { JobStatus } from '../lib/job';

defineProps<{
  status: JobStatus;
}>();
</script>

<template>
  <span class="status-pill" :data-status="status">
    {{ status.replace('_', ' ') }}
  </span>
</template>
