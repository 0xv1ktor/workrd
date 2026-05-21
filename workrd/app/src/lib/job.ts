export type JobStatus = 'open' | 'in_progress' | 'under_review' | 'completed' | 'rejected' | 'cancelled' | 'refunded' | 'unknown';

export interface Job {
  id: string;
  title: string;
  client: string;
  freelancer: string;
  status: JobStatus;
  escrowAmount: string;
  paid: string;
  deliverableUrl: string;
  verdict: string;
  reasoning: string;
  raw: string;
}

const fieldMap: Record<string, keyof Job> = {
  ID: 'id',
  Title: 'title',
  Client: 'client',
  Freelancer: 'freelancer',
  Status: 'status',
  Escrow: 'escrowAmount',
  Paid: 'paid',
  Deliverable: 'deliverableUrl',
  Verdict: 'verdict',
  Reasoning: 'reasoning',
};

export function parseJob(raw: unknown): Job | null {
  const text = String(raw ?? '');

  if (!text || text === 'Job not found') {
    return null;
  }

  const job: Job = {
    id: '',
    title: '',
    client: '',
    freelancer: '',
    status: 'unknown',
    escrowAmount: '0',
    paid: 'false',
    deliverableUrl: '',
    verdict: '',
    reasoning: '',
    raw: text,
  };

  for (const part of text.split(' | ')) {
    const divider = part.indexOf(': ');
    if (divider === -1) continue;

    const label = part.slice(0, divider);
    const value = part.slice(divider + 2);
    const key = fieldMap[label];

    if (key === 'status') {
      job.status = normalizeStatus(value);
    } else if (key) {
      job[key] = value as never;
    }
  }

  return job.id ? job : null;
}

export function normalizeStatus(status: string): JobStatus {
  if (['open', 'in_progress', 'under_review', 'completed', 'rejected', 'cancelled', 'refunded'].includes(status)) {
    return status as JobStatus;
  }

  return 'unknown';
}

export function shortAddress(address: string): string {
  if (!address) return 'Not set';
  if (address.length <= 14) return address;
  return `${address.slice(0, 6)}...${address.slice(-4)}`;
}
