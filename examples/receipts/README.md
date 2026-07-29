# Phase 6 receipt artifacts

Run the complete benchmark to generate one unsigned receipt per scenario:

```powershell
uv run python -m apps.property_operations_benchmark --mode both --output artifacts/phase6
```

Generated receipts are written under `artifacts/phase6/receipts/` and are intentionally
ignored by Git because timestamps, transaction IDs, and event hashes are run-specific. Each
receipt declares `signature: null`, the SHA-256 chain head, covered event count, effects,
approvals, verification/compensation evidence, residual effects, and its trust limitations.

Use `repository.validate_stored_receipt(...)` or
`packages.application.receipt.validate_receipt(...)` to validate a receipt against its
covered timeline. Validation detects mutation, reordering, and truncation but is not an
offline public signature check.
