# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *


@gl.evm.contract_interface
class _Recipient:
    class View:
        pass

    class Write:
        pass


class FreelancerMarket(gl.Contract):

    owner: Address
    job_counter: u256
    job_data: DynArray[str]

    def __init__(self, owner_address: str):
        self.owner = Address(owner_address)
        self.job_counter = u256(0)

    @gl.public.view
    def get_job(self, job_id: str) -> str:
        title = self._get(job_id, "title")
        if not title:
            return "Job not found"
        return (
            f"ID: {job_id} | "
            f"Title: {title} | "
            f"Client: {self._get(job_id, 'client')} | "
            f"Freelancer: {self._get(job_id, 'freelancer')} | "
            f"Status: {self._get(job_id, 'status')} | "
            f"Escrow: {self._get(job_id, 'escrow_amount')} | "
            f"Paid: {self._get(job_id, 'paid')} | "
            f"Deliverable: {self._get(job_id, 'deliverable_url')} | "
            f"Verdict: {self._get(job_id, 'verdict')} | "
            f"Reasoning: {self._get(job_id, 'reasoning')}"
        )

    @gl.public.view
    def get_job_count(self) -> u256:
        return self.job_counter

    @gl.public.view
    def get_summary(self) -> str:
        return (
            f"GenLayer Freelancer Market\n"
            f"Total Jobs: {int(self.job_counter)}\n"
            f"Escrow Balance: {int(self.balance)} wei"
        )

    @gl.public.write.payable
    def post_job(
        self,
        title: str,
        description: str,
        requirements: str,
    ) -> str:
        caller = str(gl.message.sender_address)
        escrow_amount = gl.message.value
        assert escrow_amount > u256(0), "Escrow payment required"

        job_id = str(int(self.job_counter))

        self._set(job_id, "title", title)
        self._set(job_id, "description", description[:500])
        self._set(job_id, "requirements", requirements[:500])
        self._set(job_id, "client", caller)
        self._set(job_id, "freelancer", "")
        self._set(job_id, "status", "open")
        self._set(job_id, "escrow_amount", str(int(escrow_amount)))
        self._set(job_id, "paid", "false")
        self._set(job_id, "deliverable_url", "")
        self._set(job_id, "verdict", "")
        self._set(job_id, "reasoning", "")

        self.job_counter = u256(int(self.job_counter) + 1)
        return f"Job {job_id} posted with {int(escrow_amount)} wei in escrow: {title}"

    @gl.public.write
    def accept_job(self, job_id: str) -> str:
        caller = str(gl.message.sender_address)
        assert self._get(job_id, "client"), "Job not found"
        assert self._get(job_id, "status") == "open", "Job is not open"

        self._set(job_id, "freelancer", caller)
        self._set(job_id, "status", "in_progress")

        return f"Job {job_id} accepted by {caller[:10]}..."

    @gl.public.write
    def submit_deliverable(self, job_id: str, deliverable_url: str) -> str:
        caller = str(gl.message.sender_address)
        assert self._get(job_id, "freelancer") == caller, "Only assigned freelancer can submit"
        assert self._get(job_id, "status") == "in_progress", "Job is not in progress"
        assert len(deliverable_url) >= 10, "Deliverable URL is too short"

        self._set(job_id, "deliverable_url", deliverable_url)
        self._set(job_id, "status", "under_review")

        return f"Deliverable submitted for job {job_id}. Awaiting AI verification."

    @gl.public.write
    def verify_deliverable(self, job_id: str) -> str:
        caller = str(gl.message.sender_address)
        assert self._get(job_id, "client") == caller, "Only client can verify"
        assert self._get(job_id, "status") == "under_review", "Job is not under review"

        title = self._get(job_id, "title")
        description = self._get(job_id, "description")
        requirements = self._get(job_id, "requirements")
        deliverable_url = self._get(job_id, "deliverable_url")

        def leader_fn():
            web_data = ""
            try:
                response = gl.nondet.web.get(deliverable_url)
                raw = response.body.decode("utf-8")
                web_data = raw[:3000]
            except Exception:
                web_data = "Could not fetch deliverable content."

            prompt = f"""You are an impartial AI verifier for a freelancer marketplace.
Your job is to determine if the delivered work meets the job requirements.

Job Title: {title}

Job Description:
{description}

Requirements that must be met:
{requirements}

Deliverable content fetched from {deliverable_url}:
{web_data}

Based on the requirements and the deliverable content, decide if the work was completed.

Respond ONLY with this JSON:
{{"verdict": "APPROVED", "confidence": 80, "reasoning": "two sentences explaining if requirements were met"}}

verdict must be exactly APPROVED or REJECTED, confidence is 0 to 100,
reasoning explains which requirements were or were not met.
No extra text."""

            data = gl.nondet.exec_prompt(prompt, response_format="json")
            assert isinstance(data, dict), "Verifier response must be JSON"

            verdict = data.get("verdict", "REJECTED")
            confidence = int(data.get("confidence", 50))
            reasoning = data.get("reasoning", "")

            if verdict not in ("APPROVED", "REJECTED"):
                verdict = "REJECTED"
            confidence = max(0, min(100, confidence))

            return {
                "verdict": verdict,
                "confidence": confidence,
                "reasoning": reasoning
            }

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            try:
                validator_raw = leader_fn()
                leader_data = leader_result.calldata
                validator_data = validator_raw
                if not isinstance(leader_data, dict) or not isinstance(validator_data, dict):
                    return False
                if leader_data["verdict"] != validator_data["verdict"]:
                    return False
                return abs(leader_data["confidence"] - validator_data["confidence"]) <= 15
            except Exception:
                return False

        data = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)

        verdict = data["verdict"]
        confidence = data["confidence"]
        reasoning = data["reasoning"]

        if verdict == "APPROVED":
            self._set(job_id, "status", "completed")
            self._set(job_id, "paid", "true")
            escrow_amount = self._escrow_amount(job_id)
            self._set(job_id, "escrow_amount", "0")
            self._transfer_escrow(self._get(job_id, "freelancer"), escrow_amount)
        else:
            self._set(job_id, "status", "rejected")

        self._set(job_id, "verdict", verdict)
        self._set(job_id, "reasoning", reasoning)

        return (
            f"Job {job_id} verification complete. "
            f"Verdict: {verdict} ({confidence}% confidence). "
            f"{reasoning}"
        )

    @gl.public.write
    def resubmit_deliverable(self, job_id: str, new_deliverable_url: str) -> str:
        caller = str(gl.message.sender_address)
        assert self._get(job_id, "freelancer") == caller, "Only assigned freelancer can resubmit"
        assert self._get(job_id, "status") == "rejected", "Job must be rejected to resubmit"
        assert len(new_deliverable_url) >= 10, "Deliverable URL is too short"

        self._set(job_id, "deliverable_url", new_deliverable_url)
        self._set(job_id, "status", "under_review")
        self._set(job_id, "verdict", "")
        self._set(job_id, "reasoning", "")

        return f"New deliverable submitted for job {job_id}. Awaiting re-verification."

    @gl.public.write
    def cancel_open_job(self, job_id: str) -> str:
        caller = str(gl.message.sender_address)
        assert self._get(job_id, "client") == caller, "Only client can cancel"
        assert self._get(job_id, "status") == "open", "Only open jobs can be cancelled"

        escrow_amount = self._escrow_amount(job_id)
        self._set(job_id, "status", "cancelled")
        self._set(job_id, "paid", "refunded")
        self._set(job_id, "escrow_amount", "0")
        self._transfer_escrow(caller, escrow_amount)

        return f"Job {job_id} cancelled and escrow refunded."

    @gl.public.write
    def refund_rejected_job(self, job_id: str) -> str:
        caller = str(gl.message.sender_address)
        assert self._get(job_id, "client") == caller, "Only client can refund"
        assert self._get(job_id, "status") == "rejected", "Job must be rejected to refund"

        escrow_amount = self._escrow_amount(job_id)
        self._set(job_id, "status", "refunded")
        self._set(job_id, "paid", "refunded")
        self._set(job_id, "escrow_amount", "0")
        self._transfer_escrow(caller, escrow_amount)

        return f"Job {job_id} refunded to client."

    def _get(self, job_id: str, field: str) -> str:
        key = f"{job_id}_{field}:"
        for i in range(len(self.job_data)):
            if self.job_data[i].startswith(key):
                return self.job_data[i][len(key):]
        return ""

    def _set(self, job_id: str, field: str, value: str) -> None:
        key = f"{job_id}_{field}:"
        for i in range(len(self.job_data)):
            if self.job_data[i].startswith(key):
                self.job_data[i] = f"{key}{value}"
                return
        self.job_data.append(f"{key}{value}")

    def _escrow_amount(self, job_id: str) -> u256:
        amount = self._get(job_id, "escrow_amount")
        if not amount:
            return u256(0)
        return u256(int(amount))

    def _transfer_escrow(self, recipient: str, amount: u256) -> None:
        assert amount > u256(0), "No escrow available"
        assert self.balance >= amount, "Insufficient contract balance"
        _Recipient(Address(recipient)).emit_transfer(value=amount)
