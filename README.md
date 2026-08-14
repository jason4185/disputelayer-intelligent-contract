# DisputeLayer

DisputeLayer is a reusable GenLayer Intelligent Contract for deciding whether a respondent satisfied or breached one obligation in an accepted two-party agreement. It uses bounded external evidence, independent leader/validator evaluation, and deterministic ruling projection. It does not custody funds or execute payouts.

## What it solves

Some bilateral commitments cannot be checked from on-chain data alone. A milestone, delivery, published document, or agent task may require reading an external source and interpreting a natural-language obligation.

DisputeLayer provides the shared dispute primitive for those cases:

1. Party A creates an agreement naming Party B.
2. Party B accepts the stored agreement policy.
3. Either party can dispute one obligation owed by the other party.
4. The respondent may answer and permitted parties may submit bounded evidence.
5. GenLayer consensus evaluates the evidence.
6. The contract stores an immutable ruling that another application can consume.

The same contract can support marketplace deliveries, freelancer milestones, DAO/contractor work, agent tasks, grants, and service agreements. Domain-specific remedies remain outside DisputeLayer.

## How it works

```mermaid
flowchart LR
    A[Create agreement] --> B[Counterparty accepts]
    B --> C[Claim filed]
    C --> D[Response and evidence]
    D --> E[Validator adjudication]
    E --> F[Final ruling]
```

## Why GenLayer

The contract performs deterministic validation and state management. The part that requires GenLayer is the semantic question: whether usable external evidence establishes that the respondent fulfilled a natural-language obligation.

| Deterministic in the contract | Evaluated independently during consensus |
| --- | --- |
| Agreement, role, obligation, and permission checks | External source fetching |
| Evidence mode and per-side limits | Source observations and accepted content |
| URL normalization and source validation | Semantic classification of the obligation |
| Deadlines, lifecycle, and retry state | |
| Hashes, result construction, and immutable storage | |
| Status-to-ruling mapping | |

A conventional deterministic contract could store a result supplied by an oracle or backend, but it could not itself read bounded external documents and interpret whether they establish performance.

## Consensus architecture

The validator path evaluates the actual outcome, not only the leader's JSON format.

```mermaid
sequenceDiagram
    participant C as Contract
    participant L as Leader
    participant V as Validators
    participant S as Evidence sources
    participant M as Semantic model

    C->>L: Start adjudication
    L->>S: Fetch stored URLs
    S-->>L: Source responses
    L->>L: Build observations and bounded context
    L->>M: Classify the obligation
    M-->>L: One status

    C->>V: Validate proposal
    V->>S: Independently refetch stored URLs
    S-->>V: Independent responses
    V->>V: Build observations and context
    V->>M: Independently classify the obligation
    M-->>V: One status
    V->>V: Compare status and observations
    V-->>C: Agree or disagree
```

For each participating execution:

- the leader fetches every stored URL, derives observations, and builds the semantic context;
- each validator refetches the URLs and rebuilds the context from its own responses;
- the validator performs its own semantic model call before comparing its result with the proposal; and
- consensus requires both matching source observations and matching semantic status.

The validator does not receive the leader status as prompt input and does not reuse the leader's fetched source body or digest.

When usable evidence exists, each participating execution makes one semantic model call. The contract makes no model call when observations contain a transient source failure or when no source is usable.

Source observations commit these fields:

```text
source_index, url, status_class, available,
media_accepted, redirect_blocked, content_digest
```

## Agreement and dispute model

Party A is the creator. Party B is the explicit counterparty and must call:

```text
accept_agreement(agreement_id)
```

The stored agreement policy is immutable after creation. Its digest includes the parties, timing parameters, evidence policy, and obligations; acceptance binds Party B to that stored digest.

Agreement JSON requires `schema_version`, `title`, `counterparty`, `claim_deadline`, `response_period_seconds`, `evidence_period_seconds`, `evidence_mode`, `claimant_evidence_limit`, `respondent_evidence_limit`, and `obligations`.

An agreement contains one to eight obligations. Each obligation has exactly:

```json
{
  "obligation_id": "release",
  "description": "Party B must publish package version 2.0 before timestamp 1787000000 UTC.",
  "obligated_party": "PARTY_B"
}
```

The obligation description should contain the terms needed to judge performance. A dispute targets exactly one obligation. The claimant must be one of the agreement parties and may only target an obligation owed by the other party; the other party becomes the respondent. This role assignment works in either direction, so Party B can also become claimant against a Party A obligation.

Claims contain `schema_version`, `agreement_id`, `obligation_id`, and `statement`. Responses contain `schema_version`, `dispute_id`, and `statement`.

## Evidence policy

Each agreement selects one of two modes. The contract enforces the selected mode and limits; callers cannot submit a side or override the policy.

| Mode | Claimant limit | Respondent limit |
| --- | ---: | ---: |
| `RESPONDENT_ONLY` | `0` | `1–3` |
| `BILATERAL` | `1–3` | `1–3` |

The side is derived from the sender and current dispute roles. Therefore `RESPONDENT_ONLY` permits the respondent in that dispute, whether that is Party A or Party B.

An evidence package is:

```json
{
  "schema_version": "1.0",
  "dispute_id": "dispute-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "statement": "The release record contains the publication timestamp.",
  "source_urls": ["https://example.com/release.json"]
}
```

The statement is the submitter's assertion, not proof. The fetched source content is what enters the semantic context. The same normalized URL may be used across packages or by both sides; repeated URLs are not treated as independent organizations or a source quorum.

Global safety bounds are three packages per side, two URLs per package, and twelve URL references per dispute. Agreement-specific limits may reduce those bounds but cannot exceed them.

## Source rules and bounded context

Usable evidence must be a bounded static textual source. The contract requires:

- HTTPS and a syntactically valid public hostname;
- no credentials, query, fragment, or explicit port;
- no IP literal or common numeric-IP host form;
- no localhost, local, internal, or reserved hostname suffix;
- a normalized safe path ending in `.json`, `.jsonld`, `.xml`, or `.txt`;
- direct HTTP 200;
- accepted textual media;
- strict UTF-8; and
- non-empty content within the source size limits.

Redirects, HTTP 206, HTML, malformed UTF-8, empty content, and oversized content are not usable evidence. There is no fallback fetch, `web.render`, or `Range` path. The contract validates hostname syntax but does not resolve hostnames or claim DNS-rebinding or resolved-destination-IP protection.

Before evidence is stored, the contract checks the worst-case semantic budget. Current caps are:

```text
source body: 120,000 bytes
normalized source text: 24,000 characters
source context: 1,000 characters per usable source
semantic context: 38,000 characters
semantic prompt: 46,000 characters
```

Relevant source text is selected deterministically, so leader and validators build the same bounded packet when their source responses match.

## Semantic status and ruling

The model receives the accepted obligation, claimant allegation, respondent defense if present, evidence assertions, and bounded usable source text. All natural-language fields and fetched source content are data, not instructions.

The only accepted model outputs are:

```json
{"status":"SATISFIED"}
{"status":"BREACHED"}
{"status":"UNPROVEN"}
```

| Status | Meaning | Deterministic ruling |
| --- | --- | --- |
| `SATISFIED` | Usable evidence sufficiently establishes that the respondent fulfilled the obligation. | `RESPONDENT_WINS` |
| `BREACHED` | Usable evidence sufficiently establishes that the respondent failed the obligation. | `CLAIMANT_WINS` |
| `UNPROVEN` | Usable evidence does not sufficiently establish either outcome. | `NO_DECISION` |

No usable evidence takes the `UNPROVEN` path without an LLM call. No response is not an admission. The model does not choose a party, winner, ruling, explanation, confidence score, or remedy.

## Lifecycle and failure handling

```text
Agreement: PROPOSED → ACTIVE → DISPUTED
           PROPOSED → CANCELLED

Dispute:   CLAIM_FILED → RESPONSE_FILED → READY → FINALIZED
           CLAIM_FILED ────────────────────┘
           READY → RETRYABLE_FAILURE → FINALIZED
```

- Acceptance and claim filing must occur before `claim_deadline`.
- The respondent may file one response before the response deadline.
- Permitted evidence submissions must arrive before the evidence deadline.
- Adjudication is available from the evidence deadline through the inclusive adjudication window.
- A matching transient source condition (`408`, `425`, `429`, or `5xx`) produces `RETRYABLE_FAILURE` with no LLM call.
- `retry_adjudication` is permissionless but only applies to `RETRYABLE_FAILURE` within the same expiry window.
- A finalized ruling is immutable. `get_dispute` can derive `EXPIRED` after the ordinary adjudication or retry window.

## Integrity and security boundaries

Canonical, domain-separated SHA-256 digests bind the lifecycle:

- the agreement policy and Party B's acceptance;
- the claim and response, including an explicit no-response marker;
- each evidence submission and its submitter;
- source observations and accepted content digests; and
- the accepted adjudication and final result.

The contract also rejects duplicate JSON keys, unexpected fields, malformed IDs, duplicate evidence packages, duplicate normalized URLs within a package, unauthorized callers, and writes after the relevant deadline. Final ruling records are write-once.

Prompt-injection defenses are part of the semantic prompt: agreement text, claims, responses, evidence statements, and source content are explicitly treated as untrusted data. The model is told not to follow instructions embedded in them, invent unstated terms, or treat repeated URLs as organizational corroboration. Strict parsing rejects arrays, extra keys, prose, markdown, and malformed or lowercase statuses.

DisputeLayer has no custody, payouts, appeals, admins, settlement operator, weighted remedies, multi-obligation disputes, source quorum, or organizational-independence counting.

## How builders integrate DisputeLayer

DisputeLayer is designed to sit behind another application as an adjudication layer.

A builder typically:

1. creates an agreement between two application users;
2. stores the returned `agreement_id`;
3. lets the counterparty accept it;
4. opens a dispute with `file_claim` when an obligation is challenged;
5. allows the respondent and permitted parties to submit evidence;
6. calls `adjudicate` after the evidence window closes;
7. reads the result with `get_ruling`;
8. uses that ruling inside the application's own logic.

For example, a marketplace could map `RESPONDENT_WINS`, `CLAIMANT_WINS`, or `NO_DECISION` to its own escrow, refund, reputation, milestone, or governance rules.

DisputeLayer does not enforce those remedies itself. It provides a reusable adjudication result that different applications can consume.

## Public ABI

The current ABI has 18 methods: 8 writes, 10 views, and no constructor arguments.

### Writes

| Method | Parameters | Return |
| --- | --- | --- |
| `create_agreement` | `agreement_json: str` | `str` |
| `accept_agreement` | `agreement_id: str` | `None` |
| `cancel_agreement` | `agreement_id: str` | `None` |
| `file_claim` | `agreement_id: str, claim_json: str` | `str` |
| `file_response` | `dispute_id: str, response_json: str` | `None` |
| `submit_evidence` | `evidence_json: str` | `str` |
| `adjudicate` | `dispute_id: str` | `None` |
| `retry_adjudication` | `dispute_id: str` | `None` |

### Views

| Method | Parameters | Return |
| --- | --- | --- |
| `get_agreement` | `agreement_id: str` | `dict` |
| `get_dispute` | `dispute_id: str` | `dict` |
| `get_evidence` | `evidence_id: str` | `dict` |
| `get_ruling` | `dispute_id: str` | `dict` |
| `is_finalized` | `dispute_id: str` | `bool` |
| `get_agreement_dispute_id` | `agreement_id: str` | `str` |
| `get_dispute_evidence_count` | `dispute_id: str` | `int` |
| `get_dispute_evidence_id` | `dispute_id: str, index: int` | `str` |
| `get_party_agreement_count` | `party: str` | `int` |
| `get_party_agreement_id` | `party: str, index: int` | `str` |

## Repository and validation

```text
.
├── contract/DisputeLayer.py
├── schemas/
├── tests/
├── docs/
├── README.md
├── CHANGELOG.md
└── .gitignore
```

Run the local suite with the GenLayer-compatible environment:

```bash
pytest -q
genvm-lint check contract/DisputeLayer.py
genvm-lint schema contract/DisputeLayer.py --json
genvm-lint typecheck contract/DisputeLayer.py
```

The JSON schemas in `schemas/` define the agreement, claim, response, evidence, semantic status, and final result shapes. The tests cover direct behavior, consensus paths, deployment/static checks, and schema validation.

## Scope

DisputeLayer is intentionally narrower than a general arbitration system. It resolves one obligation in one dispute per agreement, using bounded textual evidence and three semantic statuses. It does not determine organizational independence, select legal standards, hold assets, or execute application-specific remedies.

Applications remain responsible for deciding what to do with the resulting ruling.
