# Changelog

## 2026-08-13

- Allow agreements with one to eight obligations and rename the semantic schema to `status-v1.schema.json`.
- Focused v1 on one respondent-owned obligation per dispute.
- Reduced semantic output to one strict status object: `SATISFIED`, `BREACHED`, or `UNPROVEN`.
- Removed weights, relief arithmetic, joint obligations, partial satisfaction, multi-obligation findings, and semantic party attribution.
- Preserved independent leader/validator fetching and status derivation, source-observation/content-digest equivalence, strict static evidence policy, deterministic budget admission, bounded transient retries, and immutable rulings.
- Reduced semantic context to the accepted obligation, role-labeled claim/response, and bounded usable evidence packet; `accept_agreement` now reads the stored policy digest internally.
- Added immutable per-agreement evidence participation policies: `RESPONDENT_ONLY` or `BILATERAL`, with per-side package limits bounded by the global ceiling of three.
