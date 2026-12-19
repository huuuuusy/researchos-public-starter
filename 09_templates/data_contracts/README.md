<p align="right">
  <strong>English</strong> | <a href="README.zh.md">中文</a>
</p>

# Data Contracts

Defines public-safe field conventions across `ros`, exports, candidate records, relation explanations, and validation scripts.

- `researchos-primitive-contract-v1.md/json`: basic objects such as source, card, relation, candidate, confirmation, action, validation, and export.
- `researchos-capability-registry-v1.md/json`: canonical `capability_claims` plus separate legacy implementation/action records; task projections must bind to registered claims.
- `researchos-relation-semantics-contract-v1.md/json`: relation types, relation states, and people-relation safety rules.
- `researchos-extension-contract-v1.md`: extension contract for new asset classes, resource objects, workflow objects, and export targets.
- `researchos-plugin-governance-v1.schema.json`: the governance card task extensions keep (its schema id migrates in v1.8): distribution, lineage, deployment, effects, data, composition, routing, admission, and retirement contract.
- `researchos-task-extension-v1.schema.json`: executable schema for declarative task routes consumed by `scripts/plan_context.py`.
- `researchos-task-intent-v1.schema.json`: untrusted client request contract; it never grants permission, runtime scope, idempotency, or durable authority.
- `researchos-task-envelope-v1.schema.json`: server-owned pre-policy execution envelope; it separates requested values from actual runtime facts, keeps authorization unresolved, and is stripped from public projections.
- `researchos-projection-envelope-v1.schema.json`: versioned projection boundary with explicit sensitivity, freshness, status, error, and payload; written for the retired Dashboard and kept as a record until v1.8.
- `researchos-client-shell-v1.json`: the boundary of the retired Dashboard shell (surfaces, routing, ports, forbidden ownership, headless closure); no script reads it, and it is kept as a record until v1.8.
- `researchos-metadata-profile-v1.schema.json`: strict lifecycle, authority, sensitivity, export, and owner vocabulary for new Markdown metadata; legacy reading remains a separate compatibility projection.
- `researchos-rule-evolution-v1.schema.json`: candidate, bounded-trial, review-proposal, review-due and rollback semantics; never a stable Rule disposition.
