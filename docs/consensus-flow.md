# Consensus flow

`adjudicate` is permissionless at or after the evidence deadline and through the inclusive ordinary adjudication deadline. On the usable-evidence path, the leader fetches every stored URL reference once, derives source observations, builds a bounded bilateral context, and makes one semantic call. Its only semantic output is exactly `{"status":"SATISFIED"}`, `{"status":"BREACHED"}`, or `{"status":"UNPROVEN"}`.

The validator independently fetches the same references, derives the same observation shape, builds its own context, makes its own one semantic call, and parses its own status before comparing it with the leader. It does not review or anchor on the leader status. Equivalence requires exact equality of source observations and equality of `status`.

Source observations contain `source_index`, normalized `url`, `status_class`, `available`, `media_accepted`, `redirect_blocked`, and accepted `content_digest`. A 200/404 mismatch, transient-class mismatch, or body-digest drift cannot finalize merely because statuses match. Matching transient observations produce `RETRYABLE_FAILURE`; malformed semantic output or ordinary disagreement fails without a partial result.

With no usable source, neither participant calls an LLM and deterministic status is `UNPROVEN`, producing `NO_DECISION`. The LLM never chooses the ruling, party attribution, a remedy, a percentage, or an organizational-independence conclusion.
