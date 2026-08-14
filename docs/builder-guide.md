# Builder guide

Use the schemas in `schemas/` and make each obligation self-contained. Include the exact actor, deliverable, conditions, and timestamps needed to judge it; validators do not infer missing external terms. Example obligation: `Party B must publish package version X before timestamp Y.`

Create an agreement with 1–8 obligations and pass the exact counterparty address. Include an evidence policy, for example `RESPONDENT_ONLY` with claimant limit `0` and respondent limit `1`, or `BILATERAL` with claimant limit `2` and respondent limit `3`. The counterparty must call `accept_agreement(agreement_id)` before the claim deadline; the contract reads and binds the immutable stored policy digest internally. Later, either party files one claim naming exactly one obligation owed by the respondent.

The respondent may file one response. Evidence submission follows the agreement's immutable mode and per-side limits; `RESPONDENT_ONLY` rejects claimant packages, while `BILATERAL` permits both sides until their configured limits. The package statement describes what the submitter believes a source proves; it is not proof by itself. The same normalized source may be cited by both sides. Evidence admission may reject a valid-looking package if its worst-case context would exceed the deterministic budget.

After the evidence deadline, any caller may call `adjudicate`. On matching transient web observations, any caller may call `retry_adjudication` before expiry. If the result is `NO_DECISION`, the application must choose its own safe response. A ruling is not a court judgment, truth guarantee, source-authenticity guarantee, or payout instruction.

The ABI has 8 writes and 10 views. The contract does not perform EVM reads, render pages, follow redirects, hold funds, pay out, count source organizations, or provide appeals. DNS destination identity and redirect history may not be visible to the runtime; do not claim those protections.
