# Lifecycle

Agreement states are `PROPOSED → ACTIVE → DISPUTED` or `PROPOSED → CANCELLED`. The creator proposes immutable terms, including the evidence mode and per-side package limits. The exact counterparty calls `accept_agreement(agreement_id)` only when `now < claim_deadline`; the contract internally binds that acceptance to the stored policy digest and the boundary is rejected. The creator may cancel only while proposed.

A party files one immutable claim before the claim deadline. The selected obligation must exist and be owed solely by the opposing party. The claimant becomes claimant and the other party respondent. The response deadline is claim time plus the stored response period. The respondent may submit one response only while `now < response_deadline`. The evidence deadline is the original response deadline plus the stored evidence period, even if the response is early.

Evidence is accepted only while `now < evidence_deadline` and only for sides permitted by the agreement policy while their configured package limit remains. At or after that deadline, adjudication is eligible. Ordinary adjudication remains callable while `now <= evidence_deadline + evidence_period_seconds`; after that, `get_dispute` derives `EXPIRED` and the write rejects. A transient result stores `RETRYABLE_FAILURE`, and retry is permissionless through that same inclusive deadline. No response is never an automatic victory.

Final status maps deterministically: `BREACHED → CLAIMANT_WINS`, `SATISFIED → RESPONDENT_WINS`, and `UNPROVEN → NO_DECISION`. Zero usable evidence and all unusable non-transient evidence take the last path without an LLM call. A finalized result cannot be overwritten.
