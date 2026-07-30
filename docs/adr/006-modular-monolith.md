# ADR-006: Modular monolith

Status: Accepted

CommitLayer is one codebase with explicit module boundaries. Generic core/application packages cannot import Property Operations. Service extraction requires measured scaling, trust, runtime, or ownership needs.

The HTTP boundary follows the same rule: `apps.api` is generic and receives explicit dependencies, while each runnable vertical is assembled in its own composition root. Process roles remain parts of the same deployable codebase.