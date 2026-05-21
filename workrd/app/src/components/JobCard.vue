<script setup lang="ts">
import { ExternalLink, FileCheck2, UserRound } from '@lucide/vue';
import type { Job } from '../lib/job';
import { shortAddress } from '../lib/job';
import { formatWeiAmount } from '../lib/genlayer';
import StatusPill from './StatusPill.vue';

defineProps<{
  job: Job;
  active: boolean;
}>();

defineEmits<{
  select: [id: string];
}>();
</script>

<template>
  <button class="job-row" :class="{ active }" type="button" @click="$emit('select', job.id)">
    <span class="job-row-main">
      <span class="job-row-title">{{ job.title || `Job ${job.id}` }}</span>
      <span class="job-row-meta">
        <UserRound :size="15" aria-hidden="true" />
        {{ shortAddress(job.client) }}
      </span>
    </span>

    <span class="job-row-side">
      <StatusPill :status="job.status" />
      <span v-if="job.deliverableUrl" class="job-row-meta">
        <ExternalLink :size="15" aria-hidden="true" />
        Delivered
      </span>
      <span v-if="job.verdict" class="job-row-meta">
        <FileCheck2 :size="15" aria-hidden="true" />
        {{ job.verdict }}
      </span>
      <span class="job-row-meta">{{ formatWeiAmount(job.escrowAmount) }}</span>
    </span>
  </button>
</template>
