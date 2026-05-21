<script setup lang="ts">
import { CheckCheck, RefreshCw, Send, ShieldCheck, UserPlus } from '@lucide/vue';
import { computed, reactive } from 'vue';
import type { Job } from '../lib/job';
import { writeMarket } from '../lib/genlayer';

const props = defineProps<{
  job: Job | null;
  busy: boolean;
  role: 'employer' | 'freelancer';
  walletAddress: string;
}>();

const emit = defineEmits<{
  done: [];
  working: [label: string];
  error: [message: string];
}>();

const form = reactive({
  deliverableUrl: '',
  resubmitUrl: '',
});

const walletKey = computed(() => props.walletAddress.toLowerCase());
const isEmployer = computed(() => Boolean(props.job && walletKey.value && props.job.client.toLowerCase() === walletKey.value));
const isAssignedFreelancer = computed(() => Boolean(props.job && walletKey.value && props.job.freelancer.toLowerCase() === walletKey.value));
const canAccept = computed(() => Boolean(props.walletAddress && props.job?.status === 'open'));
const canSubmit = computed(() => props.job?.status === 'in_progress' && isAssignedFreelancer.value);
const canVerify = computed(() => props.job?.status === 'under_review' && isEmployer.value);
const canResubmit = computed(() => props.job?.status === 'rejected' && isAssignedFreelancer.value);
const canCancel = computed(() => props.job?.status === 'open' && isEmployer.value);
const canRefund = computed(() => props.job?.status === 'rejected' && isEmployer.value);
const title = computed(() => (props.role === 'employer' ? 'Employer actions' : 'Freelancer actions'));

async function run(label: string, functionName: string, args: unknown[]) {
  try {
    emit('working', `${label} on-chain`);
    await writeMarket(functionName, args);
    emit('done');
  } catch (error) {
    emit('error', error instanceof Error ? error.message : String(error));
  }
}
</script>

<template>
  <section class="panel action-panel">
    <div class="section-heading">
      <span>
        <ShieldCheck :size="18" aria-hidden="true" />
        {{ title }}
      </span>
    </div>

    <p v-if="!job" class="muted">Select or load a job to manage the next contract action.</p>
    <p v-else-if="!walletAddress" class="muted">Connect your wallet to send transactions.</p>

    <div v-else class="stack">
      <template v-if="props.role === 'freelancer'">
        <button class="wide-button" :disabled="!canAccept || busy" type="button" @click="run('Accepting job', 'accept_job', [job.id])">
          <UserPlus :size="17" aria-hidden="true" />
          Accept as freelancer
        </button>

        <form class="inline-form" @submit.prevent="run('Submitting deliverable', 'submit_deliverable', [job.id, form.deliverableUrl])">
          <label for="deliverable">Deliverable URL</label>
          <input id="deliverable" v-model="form.deliverableUrl" :disabled="!canSubmit || busy" placeholder="https://..." />
          <button :disabled="!canSubmit || busy || form.deliverableUrl.length < 10" type="submit">
            <Send :size="17" aria-hidden="true" />
            Submit
          </button>
        </form>

        <form class="inline-form" @submit.prevent="run('Resubmitting deliverable', 'resubmit_deliverable', [job.id, form.resubmitUrl])">
          <label for="resubmit">Resubmit URL</label>
          <input id="resubmit" v-model="form.resubmitUrl" :disabled="!canResubmit || busy" placeholder="https://..." />
          <button :disabled="!canResubmit || busy || form.resubmitUrl.length < 10" type="submit">
            <RefreshCw :size="17" aria-hidden="true" />
            Resubmit
          </button>
        </form>
      </template>

      <template v-if="props.role === 'employer'">
        <button class="wide-button" :disabled="!canVerify || busy" type="button" @click="run('Verifying deliverable', 'verify_deliverable', [job.id])">
          <CheckCheck :size="17" aria-hidden="true" />
          Verify and release
        </button>

        <button class="wide-button secondary-button" :disabled="!canCancel || busy" type="button" @click="run('Cancelling job', 'cancel_open_job', [job.id])">
          <RefreshCw :size="17" aria-hidden="true" />
          Cancel and refund
        </button>

        <button class="wide-button secondary-button" :disabled="!canRefund || busy" type="button" @click="run('Refunding job', 'refund_rejected_job', [job.id])">
          <RefreshCw :size="17" aria-hidden="true" />
          Refund rejected job
        </button>
      </template>
    </div>
  </section>
</template>
