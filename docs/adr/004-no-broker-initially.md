# ADR-004: No broker initially

Status: Accepted

No message broker is introduced. The later durable design uses a PostgreSQL outbox and polling worker until independent fan-out or throughput evidence requires a broker.
