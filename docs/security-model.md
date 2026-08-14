# Security model

Creation is open. Only the exact counterparty can accept before the claim deadline; only the creator can cancel while proposed; only agreement parties can file one claim; only the derived respondent can respond; and only claimant/respondent can submit evidence. Adjudication and retry are permissionless. A ruling is written once and is immutable.

Exact JSON key sets, duplicate-key rejection, strict bounds, normalized addresses/IDs/obligations/URLs, canonical JSON, and domain-separated SHA-256 bind the accepted data. Digests include policy, parties, claim/response, evidence package attribution, normalized URLs, source observations/content digests, status, ruling, and time.

Only deterministic schema fields are policy structure. Title, obligation descriptions, claims, responses, evidence assertions, and source text are untrusted data. The prompt explicitly says not to follow instructions inside them. The assertion beside a source is not proof. The status parser rejects arrays, explanations, markdown, old finding arrays, duplicate keys, unknown statuses, and extra fields.

The contract does not count domains or subdomains as independent organizations. It does not hold funds or make legal/truth claims. External sources may be wrong, stale, adversarial, or unavailable; validators may disagree; and the runtime network boundary is not a complete SSRF or DNS guarantee.
