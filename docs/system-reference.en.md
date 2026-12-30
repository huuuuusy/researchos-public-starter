---
type: reference
title: "ReSearchOS System Reference"
status: active
updated: 2026-12-19
sensitivity: public
---

<p align="right">
  <strong>English</strong> | <a href="system-reference.zh.md">中文</a>
</p>

# ReSearchOS System Reference

This reference defines what this repository's surfaces, states and governance boundaries mean, how the kernel and its extension ports are arranged, which code owner handles which concern, and where public-safe content belongs. Read the code map below before modifying or debugging code: choose one runtime flow and one owner file, and do not begin by scanning every script, generated JSON or alternate-language document. How to use the system is in the [User Manual](user-manual.en.md); publication, customization and extensions are in the [Governance and Extension Guide](governance-guide.en.md).

## What the system is

ReSearchOS is a small, file-based tool for individual researchers who want to preserve judgment continuity across tools, projects and time. Skill-readable Markdown with an agent client such as Claude Code or Codex, or another file-aware CLI, is the primary execution route, and `python3 scripts/ros.py` is the command-line surface for attention and decisions. This repository demonstrates mechanisms and stores no non-public research memory. Skill and agent use, generated projections, provider output and agent output are candidates or operating surfaces, never long-term authority.

This repository is a small, file-based reference tool that separates the research workflow into explicit Markdown layers: identity and direction, knowledge materials, decision records, cognition methods, people context, workflows, active state, public exports and templates. Configuration, scripts and validators support those layers. It is not for storing sensitive content and demonstrates three mechanisms. Candidate and confirmation are separated: agent-generated content enters a candidate layer first. Evidence and action are separated: materials, interpretations and next actions are tracked distinctly. Public and non-public boundaries are separated: exportable content must come from fictional, sanitized or explicitly approved sources.

This repository has no sibling private-repository discovery, federation catalog, cross-system execution, or shared runtime state. Its task extensions are local declarative descriptors that reuse the kernel; they are not connectors to a maintainer's private systems. A reusable private method may enter this repository only after it has been rewritten as a domain-neutral candidate with no source identity, path, runtime evidence, or transferred authority. ReSearchOS is not a hosted service, autonomous scientist, all-in-one research platform or polished consumer application; “OS” names the project and its explicit operating rules and does not claim platform breadth.

```text
ros today: Today and To decide, derived from the research portfolio
  -> ros context: the exact Commitment's or card's sources in a bounded packet
  -> source card + task-conditioned working deck when needed
  -> agent answer or artifact, or a copyable task packet (ros run / ros collect)
  -> ros propose: a proposed durable change enters as a candidate
  -> evidence + sensitivity review
  -> researcher decision at the researcher's own terminal
  -> validated public-safe output
```

### Three ways to run the code

[Appendix D of the User Manual](user-manual.en.md#appendix-d-what-the-first-stage-covers) compares the three ways to use the same code in plain words; this table gives the engineering detail of the same comparison.

| Capability | This repository | Personal-vault mode | Prototype in the report |
| --- | --- | --- | --- |
| Data | Fictional and public-safe | Real material under the git-ignored `personal_vault/` | Real local research material |
| Portfolio and task routing | Yes | Yes | Yes |
| Immediate result | Copyable execution brief only | Copyable execution brief only | Inline local answer or artifact |
| Review action | Candidate handoff only; no durable execution | Accept, reconfirm or decline through `ros admit` | The same, plus controlled execution |
| Local runner and execution settings | No local runner; registered maintenance actions only | No local runner; `ros run` writes a copy packet | Available with workspace-write controls |
| Sibling private-system federation | Not included: no discovery, calls or shared runtime state | Not included | Private deployment only, under local authority |
| Durable write-back (`runtime_scope` in the vault's `config/ros.json`) | No (`public_starter`) | Written once the researcher accepts through `ros admit`; an acceptance relayed by an assistant is also written, and the card marks it as not confirmed until the researcher confirms it (`personal_vault`) | The same (`private`) |
| Public export | Demo-safe content | Separate safe-export review required | Separate safe-export review required |

In personal-vault mode, your cards and the `ros` session records live under `personal_vault/`; the agent may read this repository as reference. The agent route does not depend on Codex: Claude Code, Codex or another file-aware CLI can carry it.

## Primary route and supporting surfaces

| Surface | Role | What to inspect |
| --- | --- | --- |
| `Skill/Agent` | Daily agent-assisted reading, structuring, drafting, validation and writeback proposals. | Agent Protocol, context budget, standard prompts, selected-language Markdown. |
| `ros today` | Today and To decide, derived from the research portfolio, plus written dates. | Today lists lead items in mainline plus any item whose deadline has come; support items fold into one line that `--all` expands. To decide holds lead items with no next step or an overdue check, pending judgments, and cards or judgments whose written date has come; a lead item stays in Today as well, with the number of items waiting. To change what shows up, edit the portfolio fields (`state`, `priority`, `next_step`, `deadline`). |
| `ros context`, `ros state` | One Commitment or card with its sources and open boundary. `ros state` includes each visible judgment’s conditions. Whole cards and outlines can point to other accessible judgments under the same Commitment. A section alone omits this extra summary. `ros state --cards <kind>` lists the cards of one kind with the importance, level and version each one states, and the next step of its Commitment. A judgment is marked when, for the text as it reads now, this machine holds only an agent's relay (and it says when another version was confirmed by the researcher), only a record of another version, only that it was kept as history, or no record; when a later judgment in a card that may be handed over changed it; and when its basis changed. `ros state` does not list judgments, evidence or open items that `ros context` would not deliver; it only counts them. | Read-only; the packet records what left for which session. |
| `ros map [target]` | Draws a layered time map from the records as they stand now and opens it: judgments, commitments, sources and people, their relations, and when and where each step was recorded. Without a target it starts from the overview; a target is a judgment id, a card or `commitment:<id>`. | Read-only; the ledger is not written. Only public and internal cards are drawn by default. Sensitive ones need the researcher's own answer in the terminal, and that page is deleted after viewing; private ones are only counted. `map_areas` in `config/ros.json` can name the areas of the overview. |
| `ros propose`, `ros admit`, `ros close` | Candidates, the researcher's decision and the end of a session. | In a personal vault `admit` writes the accepted change and prints a receipt that undoes it; the demo vault is copy-only and prints the change. |
| `ros run`, `ros collect` | Handoff to another assistant. | A copy packet; its answer returns only as a candidate. |

Claude Code, Codex or another file-aware agent is the primary execution surface, and Markdown remains authoritative. The web Dashboard and its local server were removed in v1.7, and the attention schedule (`ros attend`) retired with them; there is no second schedule beside the portfolio. Generated JSON files are projections, and validators check configuration, the provider registry, generated starter data and public-release boundaries.

The authority protocol and durable memory depend on no interface. Work Session, Review, admission and storage safety are kernel protocols, and the `research_portfolio` capability owns Project and Commitment lifecycle. A project remains a long-lived container, and its single current next step is the Work Item. What this repository and personal-vault mode may run and write is set out in [Appendix A of the User Manual](user-manual.en.md#what-ros-writes-in-this-repository).

## Shared governance boundaries

This section explains the shared protocol and its current kernel behavior. This repository and its demo vaults remain copy-only with fictional data and a `copy_only` handoff; a personal vault writes accepted changes and nothing more, and describing a protocol does not enable private services.

**Needs Review.** Reception includes results, artifacts, candidates, validation failures, rollback, and handoff boundaries that must be settled before task closure. It also includes bounded questions that evidence cannot decide and break-glass confirmation requests. A bounded question offers finite answers for the researcher. Break-glass confirmation closes that requirement only; it does not retroactively authorize the modification. Ordinary notifications, all tasks, material browsing, extension or provider status, raw run logs, ordering, rescheduling and reversible short-term states do not enter Review merely because they exist.

**Requirement states and completion.** `open / deferred / waiting / resolved / cancelled` form a requirement axis separate from Run, Session and Portfolio. Deferred and waiting requirements remain unclosed and need a reopening trigger; a due trigger returns them to `open`, and a missing trigger counts as open. The protocol permits `deferred` only through a direct researcher decision with a reason and a date or event trigger, confirmed at the local terminal. Agent-supplied parameters are not researcher confirmation. A non-terminal `decide defer` is recorded only as relayed, on the channel `invoker_asserted`: the item stays `open`, is still listed, and does not count toward completion; terminal confirmation records `researcher_decision`.

The ledger records three cases under the status `waiting`: a bounded question awaiting an answer, which the manual calls waiting on your answer; a researcher's triggered deferral or narrowed scope; and a blocking dependency outside the frozen scope. Only the last two are waiting in the report's sense, and the current kernel has no producer for the outside-scope dependency case. An unanswered question only waits for a person to answer; it is not an authorized deferral. Waiting because of an in-scope dependency and executor-asserted deferral do not count toward completion. For Done, the waiting set recognizes researcher-channel deferral or narrowing, including terminal-confirmed `decide defer`. An unclosed requirement for an unrecomputable previous specification (`spec:`), break-glass confirmation (`field:` and the existing bindings), or unknown in-scope coverage always keeps Done false, even if deferred, waiting, or awaiting an answer. A permitted wait does not resolve the requirement.

**Context egress.** When a cloud session agent reads a `ros context` packet, the packet leaves the machine even though that agent is not a provider. Public and internal sources may be delivered within a researcher-started session for the requested commitment or card, without another confirmation. Sensitive sources require the researcher's own confirmation at the local terminal each time; agent-supplied flags do not count. Private and unknown sensitivity are excluded. A private commitment ledger may explicitly declare selected fields as internal on the source itself; undeclared fields and titles remain private, the requested commitment id travels with the request, and the declaration does not downgrade the source. Sensitive or unknown sources cannot use that exception. A card with `exportable_to`, or an `export_policy` that forbids export, goes only to the assistants it names, and a service name typed by the caller never widens this; a named reader that is not a known assistant gets public sources only. Opening a label, a recipient, a declared field, the runtime scope or a provider takes effect once the researcher confirms it in their own terminal; tightening takes effect at once and asks nothing. In every view an agent or a pipe reads, a restricted card keeps its place without its name or content. These checks cover delivery through these commands, not files read directly or sent by hand.

Each delivery records the destination service, purpose, included sources and excluded sources. An unidentified destination remains unknown. Direct agent file reads and other command outputs, including `ros today` and `ros state`, are outside this delivery record; their egress is unknown, not proven covered. Revocation stops later deliveries and cannot retrieve prior ones. Session delivery permission does not authorize publication; this repository's safe-export policy and `copy_only` boundary still apply.

## State and authority model

ReSearchOS does not use one overloaded status field to mean everything:

| Axis | Representative states | Authority meaning |
| --- | --- | --- |
| Workflow | `active`, `processed`, `archived`, `withdrawn` | Operational progress only. |
| Evidence | `candidate`, `needs_evidence`, `supported`, `contradicted`, `bounded` | Support and uncertainty, not write-back. |
| Authority | `proposed`, `approved`, `written_back`, `validated`, `reverted` | Whether canonical memory changed and whether that change passed validation. |
| Sensitivity | `public`, `internal`, `sensitive`, `private` | How sensitive the material is; decides what `ros context` packs. |

A source path identifies input evidence; it is not a save target. A completed task remains candidate evidence unless a separate evidence decision is recorded. Approval does not become validated write-back without an explicit target and validation result. Workflow, EvidenceState, Authority, Sensitivity and EvidenceKind are defined only by `researchos-primitive-contract-v1.json`; views and app orchestration must not own another state enumeration.

Sensitivity is written in the `sensitivity` field of a card's frontmatter. Whether something may be exported is a separate matter, decided by `public_boundary`. The `sensitivity_default` of an extension descriptor and older files may still say `public_safe` or `local_only`; those values describe where material may travel, and `ros context` does not pack a card that still carries one.

## Resuming after an interruption and changes made outside ReSearchOS

This section holds the technical detail behind two short notes in [Section 6 of the User Manual](user-manual.en.md#picking-up-after-an-interruption).

**What a handoff holds.** If useful work has to survive an interruption, keep the result and a short handoff in `personal_vault/`: the question; source references and versions; the last confirmed judgment, or none; the candidate and its unresolved boundary; the next safe action; and the actual decision, mutation and validation evidence. A handoff is not permission to promote the candidate. On return, recheck changed sources before continuing. Reuse an existing valid authorization within its scope rather than asking again because a workflow phase changed.

**Checking receipts and sources.** Receipts can be read and checked from the command line alone. `receipt_cli.py validate` and `inspect` check structure only, and their output separates asserted states from checked states: producer trust is unverified, source freshness is not checked and human decisions are not authenticated. A historical receipt stays readable after its source changes, which does not establish that the current source matches. Before continuing from a handoff, run

```bash
python3 scripts/receipt_cli.py --root . recheck-source --input handoff.json --source result.md
```

with the exact relative file reference used to create the handoff. It checks identity and the current file hash and rejects missing, changed or mismatched sources; a matching checksum authenticates neither the receipt's producer nor a human decision. Keep the result file, the task plan (including extension version and resume command) and the handoff together. They are artifacts and evidence, not automatically admitted memory.

**Rerouting in another runtime.** Profile-specific task-family IDs cannot be replayed across runtimes as if they were identical. To classify a portable intent again in the destination runtime, use `python3 scripts/plan_context.py --intent-json intent.json --reroute-intent`. It discards old family suggestions, the authority owner and commitment and thread IDs, cannot reuse a prior receipt and grants no mutation or external permission; the destination rechecks sources and may ask for clarification. This is a new routing decision, not seamless continuation and not permission to export private material.

**Changes made outside ReSearchOS.** The headless CLI builds plans, checks sources and records candidate handoffs. It does not sign human decisions or perform canonical promotion. The policy and staging kernel can support controlled host actions, but arbitrary agent edits do not pass through it automatically. For an authorized change made by an external agent, keep the proposed diff, the explicit user decision in the host, the exact targets, the revisions before and after, the validation result and the rollback coordinate. Where no trusted binding exists, label the execution evidence as external-host, or unmanaged by the ReSearchOS machine gateway. The label does not deny the user's authorization; it prevents a machine grant from being invented after the fact, and a synthesized decision reference must never be called verified. A fully machine-governed external-host mutation chain requires a trusted host integration, which this release does not claim to have.

## Kernel and extension architecture

The stable kernel is the authority and result protocol, not the number of interface features. Ordinary task routes use declarative extensions; reviewed first-party capabilities use static adapters and candidate registries. Both reuse the existing Work Session, the `answer / artifact / writeback` modes, the Review boundary, the language freeze and the public-safety gate, and neither may create a second executor, Inbox, storage system or writeback path. This repository is conversation-first: `conversation_contract.py` owns result and confirmation boundaries, `repository_layout.py` declares the personal-vault layers and `plan_context.py` is the direct agent route. Generated JSON, demo data and agent output never gain durable authority, and writeback to a personal vault requires user confirmation.

### Product layers

The minimum product is the direct conversation core: a goal, the minimum relevant sources, the `answer / artifact / writeback` result protocol and human confirmation. It needs no installed extension. Everything else is a task extension: a declarative descriptor under `config/extensions/`, installed only from explicit natural-language intent with `python3 scripts/manage_extensions.py`, absent by default and reversible (the `method_comparison` example). Installable extensions must remain local, reversible and network-free, cannot write canonical memory, and cannot add a top-level page, a second conversation loop or a parallel state owner. The plugin system (`config/plugins/`, the plugin host and its validators) retired in v1.7; its maintenance route `system_evolution_review` is now a built-in conversation task.

Canonical capability claims are stable identities in the [capability registry](../09_templates/data_contracts/researchos-capability-registry-v1.md); built-in routes and task extensions are entrypoints, workflow adapters or evaluation probes. The chain is `claim -> task projection -> episode evidence -> admission receipt`, and equal strings never create an implicit identity edge. External skills stay as linked, versioned, licensed source candidates until one real capability gap and a current-model baseline justify adaptation or multi-source composition. ReSearchOS has no raw-copy mode. What extensions may do is stated once in the [governance guide](governance-guide.en.md#task-extensions).

### Stable kernel

In the technical report's terms this is the target stable kernel (Appendix B.3). In the prototype the session kernel is `scripts/ros.py` with `scripts/researchos_kernel/`.

| Invariant | Stable meaning | Extensions must not |
| --- | --- | --- |
| Source authority | Confirmed Markdown plus explicit human confirmation is authoritative. | Treat generated JSON, provider output or extension state as truth. |
| One work loop | Intent enters one Work Session and returns a visible result. | Add a parallel composer, result loop or handoff queue. |
| Result protocol | `answer` is read-only, `artifact` creates a requested file, `writeback` proposes durable change. | Invent another result mode or turn an answer into silent writeback. |
| Candidate protocol | Durable, sensitive, public or destructive changes pass Review. | Write canonical memory directly from a view or provider. |
| State ownership | Runtime ledgers, canonical Markdown and projections have separate owners. | Add ad hoc storage keys or a parallel Inbox. |
| Portfolio rules | Each Commitment keeps one current next step; Today derives from its state, priority, next step and deadline. | Treat the whole project as a dated event or keep a second schedule beside the portfolio. |
| Language and release boundary | Only the active template language is emitted; public extensions fail closed. | Load frozen-language prompts or expose unsafe content. |

The Candidate protocol row describes one use of Review; its full reception scope, given under [shared governance boundaries](#shared-governance-boundaries), also covers bounded unknowns and break-glass confirmation.

### Extension ports

| Port | Owner | Expected change radius |
| --- | --- | --- |
| Repeated task | `config/extensions/*.json` or ignored `config/extensions.local/*.json` | One descriptor, validation, rebuild. |
| Extension governance and lifecycle | `scripts/researchos_data/extension_governance.py`, `extension_docs.py`, `extension_lifecycle.py` | Fail-closed governance card, README contract and reversible local install for task extensions; no arbitrary descriptor-loaded code. |
| Registered inline action | Complete five-field action contract plus a platform-owned handler | Low-risk reversible session writes may execute inline; durable content still routes to Review. |
| Direct-dialogue route | `scripts/plan_context.py` | No task-specific Python branch for a valid descriptor. |
| Provider | `scripts/researchos_adapters/provider_registry.py` and provider config | Provider adapter, config and tests only. |
| Data projection | One builder owner | Builder, contract, fixture and projection test. |

One JSON descriptor declares the task, read tiers, result modes, workspace, sensitivity, authority boundary and paired language copy, and `scripts/plan_context.py` consumes it after `scripts/validate_task_extensions.py` checks it. Without this port a repeated task would require edits to a task catalog, prompt routing, workspace mapping, copy, validation and documentation even when the authority model does not change. The bundled example is disabled by default, so a fresh starter runs without any extension task. Task extension v1 is deliberately declarative and does not load arbitrary Python or JavaScript code; a code-extension API would require a new major core API, a migration plan, a sandbox and security model and release tests. An extension appears in the direct context router (`plan_context.py --list`), without a dedicated command.

Compatibility rules for descriptors and manifests:

- `core_api_version` must be `"1"`; unknown major versions fail closed.
- Existing v1 actions remain compatible. If an action declares any v1.1 action field, it must declare all of `confirmation_mode`, `risk`, `write_scope`, `reversible` and `public_behavior`.
- `confirmation_mode: inline` requires `execution: platform_registered`; a manifest cannot make arbitrary client code a trusted writer.
- Public Work Item actions must declare `demo_only` or `disabled` behavior unless a separately reviewed public-safe handler exists.
- Extension versions use semantic `x.y.z` form, and IDs and aliases cannot shadow core routes.
- Empty read tiers, duplicate routes or aliases, directory targets and symlinks that resolve outside the repository fail before build.
- `requires_human_confirmation: true`, `writeback_route: review` and `storage_owner: researchos_core` are machine-enforced constants, not advisory prose.
- `quick`, `standard` and `evidence` retain 1/5/8 first-pass file limits; later tiers retain earlier reads.
- A descriptor available in `public_starter` must be `public_safe` and default to `public`, `public_safe` or `local_only`.
- When `task.read_locales` or `authority.locales` is present, both `en` and `zh-CN` are required, and only the selected language's reads and authority wording enter the task packet. Both task-copy language blocks are stored, but only the selected language enters generated task data.
- A public extension fails closed if any declared Markdown read target explicitly carries `internal`, `sensitive`, `private` or `not_exportable` frontmatter.
- All durable writeback continues through the existing Review and confirmation path.
- Checked-in manifests explicitly declare distribution parity, source lineage and transformation, real deployment, research effects, data and export policy, composition, routing, maturity proof and retirement. Legacy local manifests receive only conservative compatibility defaults.

If an ordinary task extension requires edits to `scripts/ros.py`, Work Session state, Inbox stores or storage contracts, stop. Either the feature is a C4 data capability on the extension ladder, or the task port is incomplete. This change-radius gate is the practical test that the kernel stays stable as users customize the starter.

### Evolving the architecture

Splitting files further is not the default refactoring strategy. The target dependency direction is:

```text
Application Shell
  -> Capability Slices
       -> Platform Adapters
            -> Stable Kernel
```

The stable kernel owns only the authority, result, admission, run-state, context-release, Work Session, Review, request and storage-safety contracts. Platform adapters own source readers, projection builders and provider clients. One capability slice owns the commands, messages, payload schema, behavior tests and retirement condition for one user job. The application shell, `scripts/ros.py`, owns only argument parsing, startup and failure recovery. Promote logic into shared or core code only when it is a security invariant or at least three capabilities reuse it with the same meaning. A feature must not read another feature's internal state directly.


Change classes, which are distinct from the extension-ladder levels, route each change:

| Class | Default route | Boundary |
| --- | --- | --- |
| C0 content or projection refresh | canonical source -> existing builder | no kernel edit; generated diff shown separately |
| C1 repeated task | task-extension descriptor | no `ros.py`, Inbox or storage edit |
| C2 capability evolution | one capability slice | slice owners, payload contract, behavior test |
| C3 kernel change | explicit architecture review | invariant, migration, compatibility removal, release proof |

C2 and C3 changes record the user job, existing owner, replace or merge decision, dependency direction, human and generated change radius, removal condition, private and public boundary, and verification. The following signals detect accumulation and are not targets for mechanical code golf. Every owner must stay within its line budget and inside a bounded capability change radius, and C3 additions must name the owner they replace, split or make independently switchable. New validation prefers behavior, schema, authority and safety boundaries; source-token checks are reserved for load order, forbidden constructs and release boundaries. Generated projections stay separate from human-authored diffs, and the parity divergence allowlist must exactly match real divergences.

Migrations follow an order. Keep capability slices declared in the manifest rather than moving files to signal architecture. Reuse the existing candidate and extension ports before adding a new port. Sync files shared with the prototype in the technical report in a staged step, run public safety and parity checks before any public write, and never push automatically. When a slice migrates, replace implementation-token checks with behavior, schema or authority tests and delete the obsolete check in the same batch. Consider new directories only when physical movement reduces a measured dependency problem. Split a migration that simultaneously changes the kernel, more than one capability, storage semantics and private or public divergence. Do not add an abstraction without naming the owner it removes, and return an abstraction to its capability slice if no second real consumer appears within two requests.

## Code map

`scripts/ros.py` → `scripts/researchos_kernel/` + `scripts/researchos_adapters/` → versioned records and receipts. The kernel owns state-transition rules and the pure protocol contracts (admission state, candidate envelope, context and handoff receipts, task envelope, result and rule evolution); adapters supply source snapshots, staged writes (`filesystem_staging.py`), run state (`run_state.py`), the context pack (`context_pack.py`), provider dispatch (`dispatch.py`), the basis-recheck view of what changed (`change_view.py`) and the launch boundary that dispatch and the Codex runner share (provider registry, configuration and profiles, the execution port and its local CLI adapters, permission profiles and the Policy Gateway); `ros.py` is the command-line client over both. Dependencies point inward: the kernel imports nothing outside itself and the adapters import nothing from `researchos_server/`, which `scripts/validate_agent_architecture.py` enforces. Generated data is a projection, and a view or provider cannot become a source of authority.

To change code, reproduce the problem through a public entrypoint, select the owner from the table below, read that owner and only its direct collaborators, keep generated data and provider output separate from Markdown authority, and run the smallest relevant test before the release gates if the change crosses a public boundary. The default code-reading depth is L1: this map, the entrypoint and one owner module. Use L2 for direct collaborators, and a broad L3 read only for an explicit architecture or release audit.

```text
Session commands
  scripts/ros.py
    -> scripts/researchos_kernel/
    -> scripts/researchos_adapters/

Demo data and personal-vault check
  scripts/start_researchos.py
    -> scripts/build_public_starter_data.py

Direct agent route
  scripts/plan_context.py
    -> scripts/researchos_data/task_extensions.py
    -> scripts/researchos_data/extension_governance.py

Maintenance planning
  scripts/plan_evolution.py
    -> scripts/researchos_server/evolution_planner.py
    -> scripts/researchos_server/auto_update_runner.py
    -> scripts/researchos_data/maintenance_pipeline.py
    -> documented public commands
```

The builder writes `08_exports/public_starter/generated-public-starter-data.json`; with `--personal-vault` it only runs the read-only vault check and writes nothing. That file is a projection, not an editing authority. `plan_evolution.py` may show a public-repository-only evolution plan, and only its observe and safe-refresh steps run. Maintenance grows through the [controlled self-evolution control plane](self-evolution-control-plane.en.md), not autonomous self-modification.

| Concern | Primary owner | Read next only when needed |
| --- | --- | --- |
| Mode selection and runtime check | `scripts/start_researchos.py` | runtime config validator |
| Demo and personal-vault projection | `scripts/build_public_starter_data.py` | onboarding Markdown, data-contract templates |
| Research Agenda projection | `scripts/research_agenda_projection.py` | fictional demo agenda or local `06_active_context/research-portfolio.md` |
| Controlled maintenance planning | `scripts/plan_evolution.py`, `scripts/researchos_server/evolution_planner.py` | `scripts/validate_evolution_control.py`, maintenance manifest |
| Provider schema and status | `scripts/researchos_adapters/provider_registry.py`, `provider_config.py` | `config/researchos.runtime.example.json` |
| Cross-client execution contracts | `scripts/researchos_kernel/task_envelope.py`, `scripts/researchos_adapters/policy_gateway.py`, `scripts/researchos_adapters/provider_adapter.py`, `scripts/researchos_adapters/filesystem_staging.py`, `scripts/researchos_adapters/run_state.py`, `scripts/researchos_kernel/result_contract.py` | TaskIntent is untrusted; TaskEnvelope separates request from actual runtime; Policy Gateway alone issues and revalidates short-lived machine grants; Provider Adapter executes bounded provider requests; Filesystem Staging owns the working copy plus promotion, compensation and rollback receipts; Run State durably reserves idempotency before provider dispatch and reconciles only by exact correlation; Result/Error expresses machine outcomes and public-safe recovery; public projections strip private envelopes. None of these contracts owns long-term authority |
| Conversation capability, typed routing and material boundary | `scripts/researchos_data/conversation_contract.py`, `task_router.py`, `capability_registry.py`, `repository_layout.py`, `public_conversation_catalog.py` | `scripts/plan_context.py` is primary; route receipts never grant execution or write authority |
| Today and To decide (`ros today`) | `scripts/researchos_kernel/triage.py` | Read-only; derives both lists from `06_active_context/research-portfolio.md` and the open requirements |
| Markdown metadata profile | `scripts/researchos_data/metadata_profiles.py` | metadata-profile data contract and its eval; read-only projection, never a Markdown writer |
| Declarative task DIY | `config/extensions/*.json`, `scripts/researchos_data/task_extensions.py` | `scripts/plan_context.py`, task extension schema and validator |
| Extension governance and documentation | `scripts/researchos_data/extension_governance.py`, `extension_docs.py` | governance schema, `docs/extensions/<extension>/` READMEs, `scripts/validate_task_extensions.py` |
| Bundled extension lifecycle | `scripts/manage_extensions.py`, `scripts/researchos_data/extension_lifecycle.py` | Git-ignored local descriptors, extension validation |
| Codex execution and usage reporting | `scripts/researchos_server/codex_runner.py` | `scripts/researchos_adapters/command_runner.py`; kept as a boundary with no top-level caller since v1.7 |
| Low-redundancy runtime retention | `scripts/researchos_server/runtime_retention.py` | compact rebuildable logs; never delete material |
| Public safety | `scripts/validate_public_safety.py` | governance and safe-export docs |
| Agent architecture drift | `scripts/validate_agent_architecture.py` | this map and the affected owner |

### Common changes

To add or change a card field, update the relevant Markdown or data contract, the projection builder or the `ros` owner that reads it, and one regression test, keeping source fact, candidate interpretation, confirmation and generated display state distinct. To add a provider, update the provider registry, provider config validation, the runtime example, the provider section of the User Manual and the tests together; a provider is an execution adapter and never owns memory writeback or confirmation. To add a public workflow, first ask whether an existing workflow or template can absorb it; if not, add one selected-language pair, link it from the smallest route table and do not create a second onboarding path. To add a repeated task route, start from `config/extensions/method-comparison.example.json`; a valid descriptor is consumed by `scripts/plan_context.py`, so do not add task-specific branches to `scripts/ros.py`, Work Session, Inbox or storage.

### Freeze rules and boundaries

A new feature must extend or replace one existing owner and must not create a parallel Work, Review or onboarding main path. A compatibility adapter must include a migration regression and a removal condition, and the old branch is deleted after migration instead of keeping two meanings indefinitely. Modules shared with the prototype in the technical report are byte-identical by default; only files registered as divergent in that prototype's parity registry may differ, for privacy, fixture or runtime reasons. Before adding code, check whether an old branch can be removed or merged, and if an owner or a documentation route keeps growing, extract responsibility or converge the route instead of raising its budget.

Markdown materials, explicit user confirmation and documented rules are authority inputs; generated JSON, runtime stores, provider responses and agent output are projections or candidates, and `08_exports/public_starter/generated-public-starter-data.json` is generated demo data. `scripts/researchos_data/` contains the supported runtime owners `maintenance_pipeline.py`, `task_extensions.py`, `extension_governance.py`, `extension_docs.py`, `extension_lifecycle.py`, `conversation_contract.py`, `capability_registry.py`, `task_router.py`, `repository_layout.py`, `metadata_profiles.py` and `public_conversation_catalog.py`, plus `vault_check_text.py`, which holds only the messages of the read-only vault check in `build_public_starter_data.py --personal-vault`, and `vault_reminders.py`, which finds that check's three reminders (a correction seen twice, more than one current state, an old carry-over). The two headless owners `capability_registry.py` and `task_router.py` only read declarative contracts and emit non-effectful receipts; they own no provider, command, storage or canonical write. `extension_docs.py` owns the machine-checked per-extension README contract and public-documentation leak checks. `extension_governance.py` validates an extension's capability lineage, effects, composition, routing and admission but owns no runtime state. `extension_lifecycle.py` is reachable only through `scripts/manage_extensions.py` and manages only bundled task extensions in the Git-ignored `config/extensions.local/`. Research Agenda parsing is a documented top-level projection owner, not a compatibility helper. Do not add `fake-*`, `walkthrough` or `example-original-developer-*` cases: the architecture validator rejects them, and the starter keeps a single onboarding route.

### Maintainability budgets

`scripts/build_public_starter_data.py` should stay below 1,060 lines; extract a public, tested owner before adding a second responsibility. `scripts/ros.py` stays at or below 2,200 lines. A `researchos_kernel` owner stays at or below 750 lines, a `researchos_adapters` owner at or below 600 and a `researchos_server` owner at or below 1,200. A public Python entrypoint must not import removed or unsupported compatibility modules.

### Low-redundancy runtime contract

Runner JSONL compacts after 5 MB to the newest 80 merged run states, drops prompts and limits retained outputs. Generated JSON is an overwriteable, rebuildable projection, not an append-only history database. A storage advisory must never delete material or disable adjacent features.

## Files and directories

| Path | Purpose | Note |
| --- | --- | --- |
| `README.md` / `README.zh.md` | What the project is, one try-it path, boundary, document map, license. | Keep to one screen and link to docs. |
| `AGENTS.md` | Agent and LLM entrypoint. | Keep at the repository root so assistants can find it. |
| `docs/user-manual.en.md`, `docs/system-reference.en.md`, `docs/governance-guide.en.md` | The three guides, each paired with `.zh.md`. | One owner per topic; do not add a parallel guide. |
| `docs/reference/AGENT_PROTOCOL.md` | Agent reading, safety and writeback protocol. | Do not bypass confirmation. |
| `docs/reference/CONTEXT_BUDGET_PROTOCOL.md` | L-1–L3 reading ladder and budget modes. | Do not default to evidence or raw layers. |
| `docs/reference/WHERE_TO_PUT_NEW_MATERIALS.md` | Placement for raw, derived, workflow, active, export and template layers. | Do not mix raw material and derived notes. |
| `docs/reference/SAFE_EXPORT_POLICY.md` | Public-safe admission rules. | Contains no exception for sensitive export. |
| `docs/reference/PUBLIC_RELEASE_CHECKLIST.md` | Pre-release checklist. | Use with validators. |
| `LICENSE.md` / `docs/reference/COMMERCIAL_USE.md` | Source-available research license, academic redistribution allowance and commercial authorization boundary. | Keep consistent with the README. |
| `researchos.config.yml` | Default and available languages. | No API keys. |

| Directory | Put here | Do not put here |
| --- | --- | --- |
| `00_identity/` | Public positioning, principles, profile templates. | Real identity, institutions, private contact details. |
| `01_knowledge/` | Public-safe material indexes, reading notes, project knowledge. | Raw corpus, unpublished manuscripts, email or chat logs. |
| `02_decisions/` | Public-safe decision logs, judgments, tradeoffs and confirmation records. | Real collaboration, student, review or grant strategy. |
| `03_cognition/` | Methods and protocols: evidence boundary, confirmation flow, context budgeting. | Private streams of thought. |
| `04_people/` | Fictional people, public-safe personas, de-identified role templates. | Real relationship records or private contact details. |
| `05_workflows/` | Material intake, asset-type extension, lifecycle, task routing, agent collaboration, group composition, expression and self-evolution workflows. | Workflows that require private accounts or secrets. |
| `06_active_context/` | Public demo current state, next steps, risks. | Real private task lists or long history. |
| `07_archive/` | Older public notes, replaced templates, expired demos. | Material that was not public-safe originally. |
| `08_exports/` | Public demo, teaching and release materials, after safe export. | Content that has not passed safe-export review. |
| `08_exports/public_starter/` | One guided onboarding case plus card-maturity examples. | Real names, institutions, unpublished manuscripts, local paths. |
| `09_templates/` | Markdown skill format, frontmatter, card, prompt and validation templates. | Templates filled with sensitive real content. |
| `09_templates/data_contracts/` | Case, validation, relation, capability and extension field conventions. | Real runtime data or secrets. |
| `config/` | Credential-free runtime configuration (`ros.json` sets `runtime_scope: public_starter`, so this repository only offers a copy fallback; a vault made with `ros_demo.py --init` gets `personal_vault` and writes what its owner accepts), provider fields for the prototype in the technical report, case switch. | `.env`, API keys, private endpoints. |
| `config/extensions/` + `scripts/manage_extensions.py` | Local, reversible task-extension descriptors and lifecycle. | Remote installation or canonical write authority. |
| `corpus/` | Empty boundary notes for raw materials. | PDFs, email, chat logs, webpage dumps. |
| `distilled/` | Public-safe short summaries and transferable principles. | Compressed private long-term memory. |
| `evals/` | Public-safe validation examples and smoke-test formats. | Evaluations built from sensitive real materials. |
| `scripts/` | Startup, generation, validation and maintenance; `researchos_kernel/` holds the state-transition rules and protocol contracts, `researchos_adapters/` the source snapshots, staged writes, run state, context pack and provider launch boundary, `researchos_server/` the maintenance planner, the update runner and the kept Codex runner, `researchos_data/` the narrow set of reachable owners listed above. | Secrets or machine-specific paths. |
| `docs/` | Paired English and Chinese guides, the report and reference policies. | Unpaired reader documents. |

The `08_exports/public_starter/` cases feed the public demo projection by default; maintainers can switch them off as described in [Appendix E of the User Manual](user-manual.en.md#turning-off-the-demo-case), and disabled examples remain as reference-only guides. A new user's own material goes in the git-ignored `personal_vault/`, which uses the same layer layout; `08_exports/public_starter/onboarding-step-by-step.md` is the first-run guide from the demo to a personal vault. Add people, projects, talks and deeper reading only after the first result has been reviewed. A repeated new class such as email, external surveyed papers, peer-review assignments, budget, compute or dataset access that needs its own lifecycle goes through the [extension ladder](governance-guide.en.md#extension-ladder), `05_workflows/research_management/asset-type-extension-workflow.md` and `09_templates/data_contracts/researchos-extension-contract-v1.md` before any directory, template or script is added.

Official entry documents are paired by language instead of duplicated inside one agent-readable file, and each paired file carries a top-right language switch to its counterpart. Lower-level demo and case records are selected by `public_starter.content_language`: the builder includes English files for `en`, Chinese `.zh.md` files for `zh-CN` and neutral files for both. Alternate-language files remain reference-only. The builder also freezes task templates and assistant prompts to the selected content language, and generated data does not carry the inactive language's prompt and template variants, so they cannot silently enter context. Change `content_language` or pass `--language`, then rebuild, to move prompts and templates to another language.

ReSearchOS files are written as skill-readable Markdown, not only as human notes. Use the current card templates in `09_templates/`, such as `project-template.md` and `paper-template.md`, for frontmatter, the Agent Summary and evidence boundaries.

## Validation

Run the smallest relevant eval while editing. For architecture and extension changes the core checks are:

```bash
python3 scripts/validate_task_extensions.py
python3 scripts/validate_agent_architecture.py
python3 scripts/validate_public_safety.py
python3 scripts/plan_context.py --list --lang en
python3 scripts/build_public_starter_data.py
python3 -m unittest discover -s evals -p 'test_*.py'
```

Before release, run every step of `.github/workflows/validate.yml`, which is the CI for this repository; because `CITATION.cff` already carries the release date, run `validate_release_metadata.py` locally with `--expected-commit "$(git rev-parse HEAD)" --require-clean` on a committed, clean working tree, since without them it fails. Then, in a clean copied folder, run `python3 scripts/ros_demo.py` and one small personal-vault session.
