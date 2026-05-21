# Workrd GenLayer Template

Vue + Vite + TypeScript starter for the Workrd freelancer marketplace contract.

This follows the GenLayer project boilerplate shape:

- `app/` - frontend application
- `contracts/` - GenLayer intelligent contracts
- `test/` - contract test placeholder

## Requirements

- Node.js 18+
- Python 3.8+
- GenLayer Studio or local simulator

## Start

```bash
cd app
cp .env.example .env
npm install
npm run dev
```

Deploy `contracts/freelancer_market.py` in GenLayer Studio, then set the deployed address in `app/.env`:

```bash
VITE_CONTRACT_ADDRESS=0x...
```

## Contract Methods Used

- Reads: `get_summary`, `get_job_count`, `get_job`
- Payable writes: `post_job`
- Writes: `accept_job`, `submit_deliverable`, `verify_deliverable`, `resubmit_deliverable`, `cancel_open_job`, `refund_rejected_job`

The UI is intentionally a template. It wires the contract calls and gives you a clean product surface to extend with profiles, search, wallet UX, and richer dispute flows.
