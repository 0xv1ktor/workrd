<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue';
import {
  BriefcaseBusiness,
  Building2,
  CircleAlert,
  ClipboardList,
  LogOut,
  Plus,
  RefreshCw,
  Search,
  UserRound,
  WalletCards,
} from '@lucide/vue';
import ActionPanel from './components/ActionPanel.vue';
import JobCard from './components/JobCard.vue';
import StatusPill from './components/StatusPill.vue';
import {
  connectWallet,
  disconnectWallet,
  formatWeiAmount,
  getChainName,
  getContractAddress,
  getWalletAddress,
  onWalletAccountsChanged,
  parseGenAmount,
  readMarket,
  restoreWallet,
  writeMarket,
} from './lib/genlayer';
import { parseJob, shortAddress, type Job } from './lib/job';

const contractAddress = ref(getContractAddress());
const chainName = ref(getChainName());
const walletAddress = ref(getWalletAddress());
const summary = ref('Deploy the contract and add VITE_CONTRACT_ADDRESS to begin.');
const jobCount = ref(0);
const jobs = ref<Job[]>([]);
const selectedJobId = ref('');
const lookupId = ref('0');
const busyLabel = ref('');
const errorMessage = ref('');
const activeRole = ref<'employer' | 'freelancer'>('employer');
const lastSyncedAt = ref('');
const isSyncing = ref(false);
const pendingTxHash = ref('');
let refreshTimer: number | undefined;
let removeWalletListener: (() => void) | undefined;

const postForm = reactive({
  title: '',
  description: '',
  requirements: '',
  escrowAmount: '',
});

const isBusy = computed(() => Boolean(busyLabel.value));
const walletKey = computed(() => walletAddress.value.toLowerCase());
const employerJobs = computed(() => {
  if (!walletKey.value) return [];
  return jobs.value.filter((job) => job.client.toLowerCase() === walletKey.value);
});
const openJobs = computed(() => jobs.value.filter((job) => job.status === 'open'));
const reviewJobs = computed(() => employerJobs.value.filter((job) => job.status === 'under_review'));
const assignedFreelancerJobs = computed(() => {
  if (!walletKey.value) return [];
  return jobs.value.filter((job) => job.freelancer.toLowerCase() === walletKey.value);
});
const freelancerJobs = computed(() => {
  const visible = new Map<string, Job>();
  for (const job of openJobs.value) visible.set(job.id, job);
  for (const job of assignedFreelancerJobs.value) visible.set(job.id, job);
  return [...visible.values()].sort((a, b) => Number(b.id) - Number(a.id));
});
const visibleJobs = computed(() => (activeRole.value === 'employer' ? employerJobs.value : freelancerJobs.value));
const selectedJob = computed(() => visibleJobs.value.find((job) => job.id === selectedJobId.value) ?? null);
const canPostJob = computed(() => {
  if (!walletAddress.value || !postForm.title || !postForm.description || !postForm.requirements || !postForm.escrowAmount) {
    return false;
  }

  try {
    return parseGenAmount(postForm.escrowAmount) > 0n;
  } catch {
    return false;
  }
});

function setError(message: string) {
  errorMessage.value = message;
  busyLabel.value = '';
}

function syncSelection() {
  if (!visibleJobs.value.some((job) => job.id === selectedJobId.value)) {
    selectedJobId.value = visibleJobs.value[0]?.id ?? '';
  }
}

function canSeeJob(job: Job): boolean {
  if (activeRole.value === 'employer') {
    return Boolean(walletKey.value && job.client.toLowerCase() === walletKey.value);
  }

  return job.status === 'open' || Boolean(walletKey.value && job.freelancer.toLowerCase() === walletKey.value);
}

async function connect() {
  try {
    busyLabel.value = 'Connecting wallet';
    errorMessage.value = '';
    walletAddress.value = await connectWallet();
    syncSelection();
  } catch (error) {
    setError(error instanceof Error ? error.message : String(error));
  } finally {
    busyLabel.value = '';
  }
}

async function disconnect() {
  try {
    busyLabel.value = 'Disconnecting wallet';
    errorMessage.value = '';
    await disconnectWallet();
    walletAddress.value = '';
    selectedJobId.value = '';
  } catch (error) {
    setError(error instanceof Error ? error.message : String(error));
  } finally {
    busyLabel.value = '';
  }
}

async function refreshSummary(): Promise<number> {
  summary.value = await readMarket<string>('get_summary');
  jobCount.value = Number(await readMarket<bigint | number | string>('get_job_count'));
  return jobCount.value;
}

async function loadJob(id: string) {
  const job = parseJob(await readMarket<string>('get_job', [id]));
  if (!job) return null;

  const existingIndex = jobs.value.findIndex((item) => item.id === job.id);
  if (existingIndex >= 0) {
    jobs.value[existingIndex] = job;
  } else {
    jobs.value = [job, ...jobs.value].sort((a, b) => Number(b.id) - Number(a.id));
  }

  selectedJobId.value = job.id;
  return job;
}

async function refreshJobs(options: { silent?: boolean } = {}) {
  if (isSyncing.value) return;

  try {
    isSyncing.value = true;
    if (!options.silent) {
      busyLabel.value = 'Refreshing jobs';
      errorMessage.value = '';
    }

    const count = await refreshSummary();

    const loaded: Job[] = [];
    for (let id = 0; id < count; id += 1) {
      const job = parseJob(await readMarket<string>('get_job', [String(id)]));
      if (job) loaded.push(job);
    }

    jobs.value = loaded.sort((a, b) => Number(b.id) - Number(a.id));
    syncSelection();
    lastSyncedAt.value = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  } catch (error) {
    if (!options.silent) {
      setError(error instanceof Error ? error.message : String(error));
    }
  } finally {
    isSyncing.value = false;
    if (!options.silent) {
      busyLabel.value = '';
    }
  }
}

async function postJob() {
  try {
    busyLabel.value = 'Posting job on-chain';
    pendingTxHash.value = '';
    errorMessage.value = '';
    pendingTxHash.value = await writeMarket('post_job', [postForm.title, postForm.description, postForm.requirements], parseGenAmount(postForm.escrowAmount));
    postForm.title = '';
    postForm.description = '';
    postForm.requirements = '';
    postForm.escrowAmount = '';
    await refreshJobs();
  } catch (error) {
    setError(error instanceof Error ? error.message : String(error));
  } finally {
    busyLabel.value = '';
    pendingTxHash.value = '';
  }
}

async function lookupJob() {
  try {
    busyLabel.value = 'Loading job';
    errorMessage.value = '';
    const job = await loadJob(lookupId.value);
    if (!job) setError(`Job ${lookupId.value} was not found.`);
    if (job && !canSeeJob(job)) {
      syncSelection();
      setError('That job exists, but it is not available in this wallet workspace.');
    }
  } catch (error) {
    setError(error instanceof Error ? error.message : String(error));
  } finally {
    busyLabel.value = '';
  }
}

async function afterAction() {
  await refreshJobs();
  busyLabel.value = '';
  pendingTxHash.value = '';
}

watch([visibleJobs, activeRole, walletAddress], () => {
  syncSelection();
});

onMounted(async () => {
  try {
    walletAddress.value = await restoreWallet();
  } catch {
    walletAddress.value = '';
  }

  removeWalletListener = onWalletAccountsChanged((address) => {
    walletAddress.value = address;
    syncSelection();
  });

  if (contractAddress.value) {
    refreshJobs();
    refreshTimer = window.setInterval(() => {
      if (document.visibilityState === 'visible' && !isBusy.value) {
        refreshJobs({ silent: true });
      }
    }, 8000);
  }
});

onUnmounted(() => {
  if (refreshTimer) {
    window.clearInterval(refreshTimer);
  }
  removeWalletListener?.();
});
</script>

<template>
  <main class="shell">
    <header class="topbar">
      <div>
        <p class="eyebrow">GenLayer freelancer marketplace</p>
        <h1>Workrd</h1>
      </div>

      <button v-if="!walletAddress" class="account-chip" :disabled="isBusy" type="button" @click="connect">
        <WalletCards :size="18" aria-hidden="true" />
        Connect wallet
      </button>

      <div v-else class="wallet-actions">
        <span class="account-chip connected">
          <WalletCards :size="18" aria-hidden="true" />
          {{ shortAddress(walletAddress) }}
        </span>
        <button class="disconnect-button" :disabled="isBusy" type="button" @click="disconnect">
          <LogOut :size="17" aria-hidden="true" />
          Disconnect
        </button>
      </div>
    </header>

    <section class="role-switch" aria-label="Workspace">
      <button :class="{ active: activeRole === 'employer' }" type="button" @click="activeRole = 'employer'">
        <Building2 :size="18" aria-hidden="true" />
        Employer
      </button>
      <button :class="{ active: activeRole === 'freelancer' }" type="button" @click="activeRole = 'freelancer'">
        <UserRound :size="18" aria-hidden="true" />
        Freelancer
      </button>
    </section>

    <section class="status-band">
      <div>
        <span class="label">Contract</span>
        <strong>{{ contractAddress || 'Not configured' }}</strong>
      </div>
      <div>
        <span class="label">Jobs</span>
        <strong>{{ jobCount }}</strong>
      </div>
      <div>
        <span class="label">Network</span>
        <strong>{{ chainName }}</strong>
      </div>
      <div>
        <span class="label">Synced</span>
        <strong>{{ lastSyncedAt || 'Pending' }}</strong>
      </div>
      <button :disabled="isBusy || !contractAddress" type="button" @click="refreshJobs()">
        <RefreshCw :size="17" aria-hidden="true" />
        Refresh
      </button>
    </section>

    <div v-if="errorMessage" class="notice error">
      <CircleAlert :size="18" aria-hidden="true" />
      {{ errorMessage }}
    </div>

    <div v-if="busyLabel" class="notice progress-notice">
      <RefreshCw :size="18" aria-hidden="true" />
      <span>
        {{ busyLabel }}
        <small v-if="pendingTxHash">{{ shortAddress(pendingTxHash) }}</small>
      </span>
    </div>

    <section v-if="activeRole === 'employer'" class="workspace">
      <section class="panel post-panel">
        <div class="section-heading">
          <span>
            <Plus :size="18" aria-hidden="true" />
            Post a job
          </span>
        </div>

        <form class="post-form" @submit.prevent="postJob">
          <label for="title">Title</label>
          <input id="title" v-model="postForm.title" required :disabled="isBusy" placeholder="Build a responsive product page" />

          <label for="description">Description</label>
          <textarea id="description" v-model="postForm.description" required :disabled="isBusy" rows="5" placeholder="Describe the work to be delivered." />

          <label for="requirements">Acceptance requirements</label>
          <textarea id="requirements" v-model="postForm.requirements" required :disabled="isBusy" rows="5" placeholder="List the checks the AI verifier should enforce." />

          <label for="escrow">Escrow amount in GEN</label>
          <input id="escrow" v-model="postForm.escrowAmount" required :disabled="isBusy" inputmode="decimal" placeholder="1.5" />

          <button :disabled="isBusy || !canPostJob" type="submit">
            <BriefcaseBusiness :size="17" aria-hidden="true" />
            Post with escrow
          </button>
        </form>
      </section>

      <section class="panel jobs-panel">
        <div class="section-heading">
          <span>
            <ClipboardList :size="18" aria-hidden="true" />
            Employer desk
          </span>
        </div>

        <div class="metric-strip">
          <span>{{ employerJobs.length }} mine</span>
          <span>{{ reviewJobs.length }} to verify</span>
        </div>

        <form class="lookup-form" @submit.prevent="lookupJob">
          <input v-model="lookupId" inputmode="numeric" placeholder="Job ID" :disabled="isBusy" />
          <button :disabled="isBusy || !lookupId" type="submit" title="Load job">
            <Search :size="17" aria-hidden="true" />
            Load
          </button>
        </form>

        <div class="job-list">
          <JobCard v-for="job in employerJobs" :key="job.id" :job="job" :active="selectedJobId === job.id" @select="selectedJobId = $event" />
          <p v-if="!walletAddress" class="muted">Connect your employer wallet to view your jobs.</p>
          <p v-else-if="!employerJobs.length" class="muted">No jobs posted from this wallet yet.</p>
        </div>
      </section>

      <section class="detail-column">
        <section class="panel detail-panel">
          <div class="section-heading">
            <span>Selected job</span>
            <StatusPill v-if="selectedJob" :status="selectedJob.status" />
          </div>

          <div v-if="selectedJob" class="job-detail">
            <h2>{{ selectedJob.title }}</h2>
            <dl>
              <div>
                <dt>Client</dt>
                <dd>{{ shortAddress(selectedJob.client) }}</dd>
              </div>
              <div>
                <dt>Freelancer</dt>
                <dd>{{ shortAddress(selectedJob.freelancer) }}</dd>
              </div>
              <div>
                <dt>Deliverable</dt>
                <dd>
                  <a v-if="selectedJob.deliverableUrl" :href="selectedJob.deliverableUrl" target="_blank" rel="noreferrer">
                    {{ selectedJob.deliverableUrl }}
                  </a>
                  <span v-else>Not submitted</span>
                </dd>
              </div>
              <div>
                <dt>Escrow</dt>
                <dd>{{ formatWeiAmount(selectedJob.escrowAmount) }}</dd>
              </div>
              <div>
                <dt>Payment</dt>
                <dd>{{ selectedJob.paid }}</dd>
              </div>
              <div>
                <dt>Verdict</dt>
                <dd>{{ selectedJob.verdict || 'Pending' }}</dd>
              </div>
            </dl>
            <p class="reasoning">{{ selectedJob.reasoning || 'AI verification reasoning will appear here after review.' }}</p>
          </div>

          <p v-else class="muted">{{ summary }}</p>
        </section>

        <ActionPanel :job="selectedJob" :busy="isBusy" role="employer" :wallet-address="walletAddress" @working="busyLabel = $event" @error="setError" @done="afterAction" />
      </section>
    </section>

    <section v-else class="workspace freelancer-workspace">
      <section class="panel jobs-panel freelancer-board">
        <div class="section-heading">
          <span>
            <ClipboardList :size="18" aria-hidden="true" />
            Freelancer board
          </span>
        </div>

        <div class="metric-strip">
          <span>{{ openJobs.length }} open</span>
          <span>{{ assignedFreelancerJobs.length }} mine</span>
        </div>

        <form class="lookup-form" @submit.prevent="lookupJob">
          <input v-model="lookupId" inputmode="numeric" placeholder="Job ID" :disabled="isBusy" />
          <button :disabled="isBusy || !lookupId" type="submit" title="Load job">
            <Search :size="17" aria-hidden="true" />
            Load
          </button>
        </form>

        <div class="job-list">
          <JobCard v-for="job in visibleJobs" :key="job.id" :job="job" :active="selectedJobId === job.id" @select="selectedJobId = $event" />
          <p v-if="!visibleJobs.length" class="muted">No freelancer jobs loaded yet.</p>
        </div>
      </section>

      <section class="detail-column">
        <section class="panel detail-panel">
          <div class="section-heading">
            <span>Selected opportunity</span>
            <StatusPill v-if="selectedJob" :status="selectedJob.status" />
          </div>

          <div v-if="selectedJob" class="job-detail">
            <h2>{{ selectedJob.title }}</h2>
            <dl>
              <div>
                <dt>Client</dt>
                <dd>{{ shortAddress(selectedJob.client) }}</dd>
              </div>
              <div>
                <dt>Assigned freelancer</dt>
                <dd>{{ shortAddress(selectedJob.freelancer) }}</dd>
              </div>
              <div>
                <dt>Deliverable</dt>
                <dd>
                  <a v-if="selectedJob.deliverableUrl" :href="selectedJob.deliverableUrl" target="_blank" rel="noreferrer">
                    {{ selectedJob.deliverableUrl }}
                  </a>
                  <span v-else>Not submitted</span>
                </dd>
              </div>
              <div>
                <dt>Escrow</dt>
                <dd>{{ formatWeiAmount(selectedJob.escrowAmount) }}</dd>
              </div>
              <div>
                <dt>Payment</dt>
                <dd>{{ selectedJob.paid }}</dd>
              </div>
              <div>
                <dt>Verdict</dt>
                <dd>{{ selectedJob.verdict || 'Pending' }}</dd>
              </div>
            </dl>
            <p class="reasoning">{{ selectedJob.reasoning || 'AI verification reasoning will appear here after review.' }}</p>
          </div>

          <p v-else class="muted">{{ summary }}</p>
        </section>

        <ActionPanel :job="selectedJob" :busy="isBusy" role="freelancer" :wallet-address="walletAddress" @working="busyLabel = $event" @error="setError" @done="afterAction" />
      </section>
    </section>
  </main>
</template>
