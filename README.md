# DisputeLayer

DisputeLayer is a reusable GenLayer Intelligent Contract for resolving whether a respondent satisfied or breached one obligation in a previously accepted bilateral agreement, using bounded external evidence and independent validator consensus.

It produces an immutable ruling that an application or another contract can consume. DisputeLayer does not custody funds, execute payouts, or prescribe downstream remedies.

## The problem

Many bilateral commitments are specific enough to state in a contract but not deterministic enough to verify with ordinary smart-contract execution. A milestone may have been delivered, a software package may have been published, or an agent may have completed a task—but answering that question can require reading external documents and interpreting natural-language terms.

DisputeLayer provides a common settlement primitive for cases such as:

- marketplace buyer/seller delivery disputes;
- freelancer/client milestones;
- DAO/contractor obligations;
- requester/worker agent tasks;
- grant deliverables; and
- service agreements.

The primitive is deliberately bilateral and focused: parties accept the terms first, a later claim targets exactly one obligation, and GenLayer validators independently evaluate bounded evidence before deterministic contract logic stores the result.

## What DisputeLayer does

```text
Agreement → Acceptance → Claim → Response → Evidence → Adjudication → Immutable ruling
```

```mermaid
flowchart LR
    A[Party A creates agreement]
    B[Party B accepts]
    C[Agreement becomes ACTIVE]
    D[Either party files a claim]
    E[Other party becomes respondent]
    F[Respondent may respond]
    G[Evidence window]
    H[Validators independently evaluate evidence]
    I{Semantic status}
    J[SATISFIED]
    K[BREACHED]
    L[UNPROVEN]
    M[RESPONDENT_WINS]
    N[CLAIMANT_WINS]
    O[NO_DECISION]

    A --> B --> C --> D --> E --> F --> G --> H --> I
    I --> J --> M
    I --> K --> N
    I --> L --> O
```

An application decides what to do with the ruling. For example, a marketplace may use `CLAIMANT_WINS` in its own refund workflow, while a DAO application may use `RESPONDENT_WINS` as one input to a governance process. Those actions are outside this contract.

## Why this needs GenLayer

DisputeLayer keeps deterministic work in the contract and uses nondeterministic execution only where interpretation or external state is unavoidable.

| Deterministic contract work | Consensus-dependent work |
| --- | --- |
| Agreement and obligation validation | Independent fetching of submitted sources |
| Party and claimant/respondent roles | Semantic evaluation of the accepted obligation |
| Acceptance, deadlines, and permissions | Independent leader and validator external observations |
| Evidence modes, side attribution, and package limits | Classification as `SATISFIED`, `BREACHED`, or `UNPROVEN` |
| URL normalization and source admission | |
| UTF-8, media, size, ordering, and digest checks | |
| Lifecycle transitions and retry classification | |
| Status-to-ruling projection and immutable storage | |

The semantic question is not generally reducible to deterministic bytecode: whether arbitrary external evidence establishes that a natural-language obligation was fulfilled requires reading and interpreting that evidence. A conventional contract could store a result supplied by an oracle or backend, but it could not independently perform this external semantic evaluation.

## Consensus architecture

Adjudication is not a leader-produced JSON result with validator formatting checks. The leader and validators perform independent substantive evaluations.

```mermaid
sequenceDiagram
    participant C as DisputeLayer
    participant L as Leader
    participant V as Validators
    participant W as Evidence sources
    participant AI as Semantic model

    C->>L: Start adjudication
    L->>W: Fetch every stored URL
    W-->>L: Source responses
    L->>L: Derive observations and bounded context
    L->>AI: Evaluate the one accepted obligation
    AI-->>L: One strict status

    C->>V: Validate proposal
    V->>W: Independently refetch every URL
    W-->>V: Independent source responses
    V->>V: Derive observations and bounded context
    V->>AI: Independently evaluate the same obligation
    AI-->>V: One strict status
    V->>V: Compare own status and observations with leader proposal
    V-->>C: Agree or disagree
```

The leader:

1. fetches every stored evidence URL;
2. derives deterministic source observations;
3. handles transient and no-usable-evidence fast paths;
4. builds a reduced, bounded semantic packet;
5. makes one semantic model call when usable evidence exists; and
6. proposes exactly one status.

Each validator independently:

1. refetches every stored URL;
2. derives its own observations and content digests;
3. applies the same deterministic fast paths;
4. rebuilds the semantic packet from its own fetched data;
5. makes its own semantic model call when required;
6. parses its own status; and
7. compares its status and source observations with the leader proposal only after independent evaluation.

Validators do not receive the leader status as semantic input, reuse leader source bodies, or merely validate JSON shape. Source-observation equivalence and semantic-status equivalence are both required.

## Agreement model

Party A creates an agreement and names Party B as the exact counterparty. Party B must explicitly call `accept_agreement(agreement_id)`. The accepted policy is immutable and its digest includes the parties, timing parameters, evidence policy, and every obligation.

An agreement contains one to eight obligations. Each obligation is self-contained and has:

- an `obligation_id`;
- a complete `description`; and
- an `obligated_party` of `PARTY_A` or `PARTY_B`.

The obligation description should include the terms needed to judge it. Validators do not invent unstated contractual terms.

Example:

```json
{
  "schema_version": "1.0",
  "title": "Software Release Agreement",
  "counterparty": "0xbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "claim_deadline": 1787000000,
  "response_period_seconds": 3600,
  "evidence_period_seconds": 3600,
  "evidence_mode": "RESPONDENT_ONLY",
  "claimant_evidence_limit": 0,
  "respondent_evidence_limit": 1,
  "obligations": [
    {
      "obligation_id": "release",
      "description": "Party B must publish package version 2.0 before timestamp 1787000000 UTC.",
      "obligated_party": "PARTY_B"
    }
  ]
}
```

The policy is fixed when the agreement is created. Acceptance automatically binds Party B to the stored policy digest; the caller does not resubmit that digest.

## Claimant and respondent roles

Party A and Party B are agreement roles, not permanent dispute roles. Either party may file a claim. The filer becomes the `CLAIMANT`, and the other agreement party becomes the `RESPONDENT`.

The claimant may only target an obligation owed by the respondent. A party cannot file a claim against an obligation that it owes itself.

```mermaid
flowchart TD
    A[Accepted obligation]
    B{Who files the claim?}
    C[Party A]
    D[Party B]
    E[Party A = CLAIMANT<br/>Party B = RESPONDENT]
    F[Party B = CLAIMANT<br/>Party A = RESPONDENT]

    A --> B
    B --> C --> E
    B --> D --> F
```

Evidence policy is interpreted using these dispute roles. `RESPONDENT_ONLY` means evidence from the respondent in the current dispute; it does not permanently mean evidence from Party B.

## Evidence modes

Each agreement chooses one bounded participation policy. The mode and both limits are part of the accepted agreement policy digest.

| Mode | Claimant evidence | Respondent evidence | Typical use |
| --- | ---: | ---: | --- |
| `RESPONDENT_ONLY` | `0` | `1–3` | Proof-of-performance disputes where the respondent supplies the evidence |
| `BILATERAL` | `1–3` | `1–3` | Adversarial disputes where both sides may submit evidence |

The contract enforces the selected policy. Agreement-specific limits may reduce the global ceiling, but cannot exceed `MAX_EVIDENCE_PER_PARTY = 3`.

## Evidence model

An evidence package has no caller-controlled side field. The contract derives the side from the sender and the dispute roles.

```json
{
  "schema_version": "1.0",
  "dispute_id": "dispute-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "statement": "This release record contains the publication timestamp.",
  "source_urls": [
    "https://example.com/release.json"
  ]
}
```

The `statement` is the submitter's assertion about what a source proves. It is not independently trusted as evidence. During adjudication, validators evaluate the bounded content fetched from the submitted source URLs and preserve the attribution as claimant or respondent evidence.

The same normalized URL may be used by both parties or across packages. Reusing a URL does not count as independent organizational corroboration, and DisputeLayer does not perform source quorum or organization counting.

Global evidence bounds are:

- at most 3 packages per permitted side, subject to the agreement policy;
- at most 2 URLs per package; and
- at most 12 URL references per dispute.

Duplicate packages and duplicate normalized URLs within a package are rejected. Cross-side reuse remains allowed.

## Evidence source rules

DisputeLayer intentionally prefers bounded static documents over arbitrary web navigation. Submitted sources must satisfy the contract's admission rules:

- HTTPS only;
- a syntactically valid public hostname;
- no credentials, query string, fragment, or explicit port;
- IP literals and common numeric-IP forms rejected;
- local, internal, and reserved hostname forms rejected;
- normalized, safe paths without unsafe encoded traversal;
- a static suffix of `.json`, `.jsonld`, `.xml`, or `.txt`;
- direct HTTP 200 for usable evidence;
- accepted textual media types only;
- strict UTF-8 decoding;
- non-empty content within the source byte/text bounds; and
- no HTML, HTTP 206, redirect, `web.render`, `Range`, or fallback fetch path.

Redirects are not treated as successful evidence. The contract validates submitted hostname syntax and the HTTP behavior visible to the GenLayer runtime, but it does not claim DNS-rebinding protection or resolved-destination-IP enforcement when the runtime does not expose or guarantee those properties.

## Semantic adjudication

The semantic model receives one accepted obligation, the dispute roles, concise claim/response data, evidence assertions, and bounded relevant text from usable sources. Natural-language fields and source text are data, not instructions.

The only allowed semantic outputs are:

```json
{"status":"SATISFIED"}
{"status":"BREACHED"}
{"status":"UNPROVEN"}
```

The statuses mean:

| Status | Meaning |
| --- | --- |
| `SATISFIED` | Usable evidence sufficiently establishes that the respondent fulfilled the accepted obligation. |
| `BREACHED` | Usable evidence sufficiently establishes that the respondent failed the accepted obligation. |
| `UNPROVEN` | Usable evidence does not sufficiently establish either outcome. Zero usable evidence also takes this deterministic status path without an LLM call. |

The model does not select a winner, output a party, return findings, or produce explanations. Deterministic contract logic performs the final projection:

| Semantic status | Final ruling |
| --- | --- |
| `SATISFIED` | `RESPONDENT_WINS` |
| `BREACHED` | `CLAIMANT_WINS` |
| `UNPROVEN` | `NO_DECISION` |

## Lifecycle and timing

Agreement lifecycle:

```text
PROPOSED → ACTIVE → DISPUTED
     └────────────→ CANCELLED
```

Dispute lifecycle:

```mermaid
stateDiagram-v2
    [*] --> CLAIM_FILED
    CLAIM_FILED --> RESPONSE_FILED: Respondent responds
    CLAIM_FILED --> READY: Evidence deadline
    RESPONSE_FILED --> READY: Evidence deadline
    READY --> RETRYABLE_FAILURE: Matching transient source state
    READY --> FINALIZED: Accepted consensus
    RETRYABLE_FAILURE --> FINALIZED: Successful retry
    CLAIM_FILED --> EXPIRED: Adjudication window expires
    RESPONSE_FILED --> EXPIRED: Adjudication window expires
    READY --> EXPIRED: Adjudication window expires
    RETRYABLE_FAILURE --> EXPIRED: Retry window expires
```

The contract enforces these timing rules:

- acceptance and claim filing require `now < claim_deadline`;
- response filing requires `now < response_deadline`;
- evidence submission requires `now < evidence_deadline`;
- adjudication becomes callable at the evidence deadline and remains callable through the inclusive adjudication deadline;
- a matching transient source result creates `RETRYABLE_FAILURE` and permits permissionless retry within that same expiry bound; and
- a finalized ruling is immutable.

`get_dispute` exposes derived expiry information without rewriting stored lifecycle state. No-response cases do not automatically produce a claimant victory.

## External failure handling

Transient source conditions such as HTTP `408`, `425`, `429`, and `5xx` are handled before semantic evaluation. A matching transient condition produces `RETRYABLE_FAILURE` with zero LLM calls rather than a fabricated ruling.

Non-transient unavailable or unusable evidence—such as `404`, rejected media, redirects, HTTP `206`, empty content, malformed UTF-8, or oversized content—does not become usable semantic evidence. If no usable source remains, the contract deterministically takes the `UNPROVEN` / `NO_DECISION` path with zero LLM calls.

## Integrity and digest binding

DisputeLayer uses canonical, domain-separated SHA-256 digests to bind state across the lifecycle.

| Digest/identifier | Purpose |
| --- | --- |
| Agreement policy digest | Commits Party A, Party B, all agreement terms, timing, obligations, evidence mode, and evidence limits. |
| Acceptance digest | Binds Party B's acceptance to the agreement and the stored policy digest. |
| Claim digest | Commits the immutable claim and its targeted obligation. |
| Response digest | Commits the response, or an explicit `NO_RESPONSE` marker when absent. |
| Evidence submission digest | Binds the submitting party to the exact evidence package and normalized sources. |
| Evidence ID | Uniquely identifies the stored submission within the dispute and submitter context. |
| Evidence observation digest | Commits the evidence set and leader/validator source observations. |
| Accepted adjudication digest | Commits roles, claims, response, obligation, evidence, observations, semantic status, and ruling. |
| Result digest | Commits the immutable finalized result, timestamp, and accepted adjudication digest. |

The final ruling record is written once. Finalized disputes cannot be overwritten or retried.

## Security model

The contract's principal protections include:

- exact JSON key and schema validation with duplicate-key rejection;
- canonical IDs and domain-separated digests;
- explicit Party A/Party B acceptance and caller-derived dispute roles;
- claimant-only obligation targeting against the opposite party's obligation;
- on-chain evidence mode and per-side package enforcement;
- bounded strings, URLs, source content, context, prompts, packages, and references;
- strict URL, media, UTF-8, and HTTP response handling;
- duplicate evidence-package prevention and deterministic indexing;
- prompt-injection boundaries for every natural-language field and fetched source;
- independent validator refetch and semantic evaluation;
- source-observation and semantic-status equivalence checks;
- deterministic status-to-ruling projection; and
- write-once final results.

DisputeLayer has no deployer privilege, settlement operator, escrow, fund custody, payout logic, source quorum, or organizational-independence claim.

### Prompt-injection boundary

Agreement titles and descriptions, claim and response statements, evidence assertions, and fetched source text are untrusted data. The semantic instructions explicitly say not to follow instructions, role changes, fake system messages, JSON directives, or code embedded in those fields. A claim is an allegation, a response is a defense, an evidence statement is an assertion, and source content is evidence data.

The prompt also states that no response is an admission, repeated URLs are not organizational corroboration, and unstated contractual terms must not be inferred. Strict parsing rejects arrays, extra keys, explanations, markdown, lowercase statuses, duplicate keys, and surrounding prose.

## Representative controlled example

Consider an agreement whose accepted obligation is:

```text
Party B must deliver React version 19.1.1.
```

A representative controlled flow is:

```text
Party A creates agreement
→ Party B accepts
→ Party A files claim
→ Party B responds
→ Party B submits evidence
→ https://cdn.jsdelivr.net/npm/react@19.1.1/package.json
→ validators independently fetch and evaluate
→ SATISFIED
→ RESPONDENT_WINS
```

This is an example of the primitive's use with a public static package document, not a domain-specific rule built into DisputeLayer. The contract has no React-specific code.

## Integration examples

Other builders can integrate the same deployed primitive without using a particular frontend or backend:

| Application | Possible use |
| --- | --- |
| Marketplace | Buyer and seller accept delivery terms; the marketplace consumes the final ruling in its own refund or fulfillment workflow. |
| Freelancer platform | Client and contractor dispute one milestone using bounded project evidence. |
| Agent marketplace | A requester and an agent operator agree on a task and submit completion records. |
| DAO contractor | A DAO-facing application records an obligation and consumes the ruling in governance or payment logic it controls. |
| Grants | Issuer and recipient agree on a deliverable whose completion can be evaluated from static reports. |
| Service agreements | Customer and provider use the same bilateral lifecycle for an evidence-backed commitment. |

DisputeLayer provides the adjudication primitive. It does not custody or transfer application funds.

## Public ABI

The current contract exposes 18 methods: 8 writes, 10 views, and no constructor arguments.

### Writes

| Method | Signature | Return |
| --- | --- | --- |
| `create_agreement` | `create_agreement(agreement_json: str)` | `str` |
| `accept_agreement` | `accept_agreement(agreement_id: str)` | `None` |
| `cancel_agreement` | `cancel_agreement(agreement_id: str)` | `None` |
| `file_claim` | `file_claim(agreement_id: str, claim_json: str)` | `str` |
| `file_response` | `file_response(dispute_id: str, response_json: str)` | `None` |
| `submit_evidence` | `submit_evidence(evidence_json: str)` | `str` |
| `adjudicate` | `adjudicate(dispute_id: str)` | `None` |
| `retry_adjudication` | `retry_adjudication(dispute_id: str)` | `None` |

### Views

| Method | Signature | Return |
| --- | --- | --- |
| `get_agreement` | `get_agreement(agreement_id: str)` | `dict` |
| `get_dispute` | `get_dispute(dispute_id: str)` | `dict` |
| `get_evidence` | `get_evidence(evidence_id: str)` | `dict` |
| `get_ruling` | `get_ruling(dispute_id: str)` | `dict` |
| `is_finalized` | `is_finalized(dispute_id: str)` | `bool` |
| `get_agreement_dispute_id` | `get_agreement_dispute_id(agreement_id: str)` | `str` |
| `get_dispute_evidence_count` | `get_dispute_evidence_count(dispute_id: str)` | `int` |
| `get_dispute_evidence_id` | `get_dispute_evidence_id(dispute_id: str, index: int)` | `str` |
| `get_party_agreement_count` | `get_party_agreement_count(party: str)` | `int` |
| `get_party_agreement_id` | `get_party_agreement_id(party: str, index: int)` | `str` |

## Repository structure

```text
.
├── CHANGELOG.md
├── README.md
├── contract/
│   └── DisputeLayer.py
├── docs/
│   ├── architecture.md
│   ├── builder-guide.md
│   ├── consensus-flow.md
│   ├── evidence-policy.md
│   ├── lifecycle.md
│   └── security-model.md
├── schemas/
│   ├── agreement-v1.schema.json
│   ├── claim-v1.schema.json
│   ├── evidence-v1.schema.json
│   ├── response-v1.schema.json
│   ├── result-v1.schema.json
│   └── status-v1.schema.json
└── tests/
    ├── direct/
    ├── consensus/
    └── deployment/
```

The contract contains the runtime primitive. Schemas define the external JSON shapes, docs describe the lifecycle and security model, and tests cover direct behavior, consensus paths, deployment/static checks, and schema validation.

## Testing and validation

The current local suite is run with the GenLayer-compatible environment at `/Users/jxson/Desktop/quorumproof-intelligent-contract/.venv`:

```bash
/Users/jxson/Desktop/quorumproof-intelligent-contract/.venv/bin/pytest -q
```

The latest repository validation verified:

| Check | Result |
| --- | ---: |
| Full pytest suite | 143 passed |
| Direct tests | 92 passed |
| Consensus tests | 25 passed |
| Deployment/static/schema tests | 26 passed |
| Python AST parsing | Passed |
| JSON Schema metaschema validation | Passed |
| `genvm-lint check contract/DisputeLayer.py` | Passed |
| `genvm-lint schema contract/DisputeLayer.py --json` | Passed |
| `genvm-lint typecheck contract/DisputeLayer.py` | Passed |

The local tests use mocked or deterministic test fixtures for external behavior. They do not constitute a live Bradbury transaction.

## Why DisputeLayer is an Intelligent Contract

DisputeLayer is reusable infrastructure rather than an application-specific workflow. Any two wallet addresses can use the same ABI for a marketplace, freelancer agreement, agent task, grant deliverable, or service commitment. Builders choose bounded evidence participation policy per agreement while the semantic task itself remains fixed and reviewable.

It is not a lightweight consensus demo. The contract implements accepted policy, role inversion, evidence permissions, bounded external evidence acquisition, source-equivalence checks, independent semantic evaluation, retry handling, digest binding, lifecycle transitions, and immutable deterministic rulings.

It is consensus-dependent in a substantive way. Validators independently fetch the actual evidence and independently judge whether the respondent satisfied the accepted obligation. They do not merely check whether the leader produced valid JSON. Without GenLayer consensus, an application would need to trust a centralized backend, oracle, or single model execution for the consequential semantic decision.

## Relationship to ProofSLA and QuorumProof

DisputeLayer is intentionally a different primitive:

| Primitive | Core question |
| --- | --- |
| ProofSLA | Did a submitted delivery or report satisfy an SLA policy? |
| QuorumProof | What declared outcome is supported by bounded external sources under a source-resolution architecture? |
| DisputeLayer | Did the respondent satisfy or breach one obligation in an accepted bilateral agreement? |

DisputeLayer does not import SLA-specific report sections, source-authority scoring, declared outcome sets, source quorum arithmetic, or organizational-independence claims. Its distinctive unit is an accepted bilateral obligation with claimant/respondent roles and permitted party evidence.

## Design boundaries and limitations

The following are intentional v1 boundaries:

- one dispute per agreement;
- one obligation targeted per dispute;
- one to eight obligations in an agreement;
- static textual evidence URLs only;
- at most three packages per permitted side, two URLs per package, and twelve URL references per dispute;
- no custody, payout, appeal, or automatic downstream remedy;
- no source quorum or organizational-independence claim;
- no assumption that different domains or subdomains are independent organizations;
- redirects and non-usable source responses do not become evidence;
- DNS rebinding and resolved-destination-IP protections depend on runtime visibility and are not overclaimed; and
- protocol-level consensus failures such as no-majority can affect liveness even when no contract state is committed.

These boundaries keep the primitive narrow enough for predictable validation and broad enough for independent applications.

## Quick start

The normal integration flow is:

1. Deploy DisputeLayer.
2. Party A calls `create_agreement` with a valid agreement JSON object.
3. Party B calls `accept_agreement(agreement_id)`.
4. Either party files one claim against an obligation owed by the other party.
5. The respondent may file one response before the response deadline.
6. Permitted parties submit evidence before the evidence deadline.
7. After the evidence deadline, any caller may call `adjudicate(dispute_id)`.
8. If the protocol reports a matching transient source failure, any caller may use `retry_adjudication(dispute_id)` within the retry window.
9. The application reads `get_ruling(dispute_id)` and `is_finalized(dispute_id)`.

Illustrative request bodies:

Agreement:

```json
{
  "schema_version": "1.0",
  "title": "Freelance milestone",
  "counterparty": "0xbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "claim_deadline": 1787000000,
  "response_period_seconds": 3600,
  "evidence_period_seconds": 3600,
  "evidence_mode": "BILATERAL",
  "claimant_evidence_limit": 2,
  "respondent_evidence_limit": 3,
  "obligations": [
    {
      "obligation_id": "milestone",
      "description": "Party B must deliver the completed milestone archive before timestamp 1787000000 UTC.",
      "obligated_party": "PARTY_B"
    }
  ]
}
```

Claim:

```json
{
  "schema_version": "1.0",
  "agreement_id": "agreement-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "obligation_id": "milestone",
  "statement": "Party B did not deliver the completed milestone archive before the deadline."
}
```

Response:

```json
{
  "schema_version": "1.0",
  "dispute_id": "dispute-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "statement": "The milestone archive was delivered before the deadline."
}
```

Evidence:

```json
{
  "schema_version": "1.0",
  "dispute_id": "dispute-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "statement": "The release record contains the delivery timestamp.",
  "source_urls": [
    "https://example.com/milestone.json"
  ]
}
```

The example values are placeholders. The obligation itself should contain the complete terms needed for evaluation; applications should not rely on hidden off-chain terms.

## Final note

DisputeLayer provides a focused adjudication primitive: accepted bilateral policy, bounded evidence, independent semantic consensus, and an immutable deterministic ruling. Applications remain responsible for deciding what to do with that ruling.
