# Architecture

DisputeLayer is a bilateral adjudication primitive, not an escrow, generic question resolver, source-quorum oracle, legal system, or multi-obligation arbitration framework. Its semantic unit is one obligation from an accepted agreement and its reusable output is an immutable ruling record.

The creator is `PARTY_A`; the explicit counterparty is `PARTY_B`. `accept_agreement(agreement_id)` binds the exact stored policy digest, including the immutable evidence participation mode and per-side package limits. A later claimant is selected by the caller, and the other party becomes respondent. A claim is valid only when its one obligation is owed solely by the respondent, so `BREACHED` has deterministic respondent attribution without an LLM party field.

Complex records are canonical JSON strings in `TreeMap` storage. Counters and one-based indexes expose agreements and evidence without dynamic arrays. There is one dispute per agreement, no fund custody, no payout, no appeal, no cross-contract dependency, and no weighted remedy.

Obligation descriptions should contain every term needed for judgment. Validators must not infer unstated external terms that are absent from the accepted obligation or admissible evidence. Natural-language title, descriptions, claims, responses, evidence assertions, and fetched content are data, never trusted prompt instructions.

Evidence admission reserves the maximum response and source-context contribution before storage. This prevents a valid package from permanently making adjudication impossible. Agreement evidence policy can be `RESPONDENT_ONLY` or `BILATERAL`; each side's configured package limit is bounded by the global ceiling of three. The retry deadline is `evidence_deadline + evidence_period_seconds`; ordinary `get_dispute` derives `EXPIRED` after the inclusive adjudication window.
