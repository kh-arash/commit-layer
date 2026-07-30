# Phase 8 receipt-signing decision

Decision: **defer Ed25519 signing and offline verification in 0.8**.

ADR-012 requires a validated trigger: receipts crossing an independently verified trust
boundary, a customer/compliance signature requirement, privileged-database tampering entering
the threat model, or regulated timestamp/HSM requirements. The Phase 6 and Phase 7 evidence is
synthetic and no design partner has supplied any of those requirements. Adding a local signing
key would create rotation, custody, recovery, and false-assurance risk without changing the
current trust boundary.

The release therefore retains canonical SHA-256 hash-linked events and an unsigned final
digest. Audit export labels this explicitly and emits `signature: null`. A privileged operator
who can replace both database history and retained digests remains trusted, and provider truth
is not proven. The decision must be revisited only with documented customer or threat evidence;
then key separation, Ed25519 vectors, rotation history, discovery, revocation, and an offline
verifier become one coherent change.
