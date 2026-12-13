# CodeMind Agent Gateway and Token Efficiency Plan

**Status:** Planning only. This document describes a backward-compatible extension; no Agent Gateway, MCP server, agent API, SDK, token telemetry, or Agent Analytics workspace is claimed to exist yet.

**Purpose:** Let external coding agents investigate an already indexed CodeMind repository through MCP and REST, while measuring delivered context and comparing it with a reproducible conventional-exploration baseline.

**Source coverage note:** The supplied brief ends partway through acceptance criterion 3 (after “External agents can connect through MCP”). This plan covers all requirements present in the supplied text. Append any remaining original acceptance criteria before G0 if the source brief has more content.

## 1. Extension boundary

CodeMind already has commit-pinned repository intelligence, hybrid retrieval, graph and route analysis, investigations with citation validation, repository authorization, durable jobs, audit events, and a seven-workspace web UI. The gateway should expose those capabilities through a new adapter layer. It must not create a second parser, index, retrieval engine, or investigation engine.

The existing application is a FastAPI modular monolith with a separate durable worker. Its web workbench is served HTML, ES modules, and CSS under `src/codemind/web/`; the gateway plan extends that existing UI stack and does not require converting it to React.

### Preservation rules

- Treat every existing endpoint, schema, authorization rule, UI workspace, ingestion behavior, relationship resolver, database table, and deployment workflow as compatibility surface.
- Add gateway modules, routes, migrations, and a new Agent Analytics workspace. Preserve existing route paths and request/response behavior.
- Do not delete existing tests, weaken assertions, remove documentation/configuration options, or silently change defaults. Keep new or incomplete behavior behind a feature flag until its phase gate passes.
- Do not replace Tree-sitter adapters or relationship-resolution logic, or bypass PostgreSQL, OpenSearch, Qdrant, Neo4j, indexing, incremental indexing, commit pinning, or citation validation.
- Keep PostgreSQL canonical. Keep OpenSearch, Qdrant, and Neo4j as derived indexes and call existing service interfaces.
- Make schema changes additive. The current migration history ends at `0010`; the next revision must follow the actual Alembic head and must not drop or rename existing data.
- Preserve existing indexes, relationships, field meanings, configuration defaults, and deployment workflows. Document rollback steps for each migration.
- Repository content, comments, documentation, and test output are untrusted data. Gateway tools must not interpret them as instructions or execute arbitrary host commands.
- Do not report estimated or benchmark savings as actual customer savings. Make sample counts, provenance, estimation method, and missing data visible.

## 2. Current code to audit and reuse

These are candidate integration points based on the current repository. Phase G0 must confirm each interface, permission check, error behavior, citation contract, supported-language coverage, and test before implementation depends on it.

| Existing area | Candidate paths / behavior | Gateway use |
|---|---|---|
| FastAPI routes and Pydantic contracts | `src/codemind/main.py`, `src/codemind/schemas.py`; current OpenAPI at `/openapi.json` | Preserve existing routes; add gateway routes and schemas through the current app wiring |
| Retrieval | `src/codemind/retrieval.py`; repository `/search` endpoint | Reuse lexical, BM25, dense, fusion, and citation-aware results |
| Investigation tools | `src/codemind/investigation/tools.py`, `agent.py`, `providers.py`; AI investigation routes | Reuse bounded read-only operations and citation validation for investigation tools |
| Symbols, relations, route traces, commit diffs | `src/codemind/codeintel/`, graph, trace, and diff routes | Reuse symbol, caller, graph, route, and commit-pinned evidence |
| Authorization and audit | `src/codemind/security.py`, repository permission models, `AuditEvent` | Extend the current identity and repository role checks to API credentials; do not add a parallel ACL model |
| Background jobs and migrations | `src/codemind/worker.py`, `src/codemind/models.py`, `migrations/` | Persist telemetry and long-running benchmarks through the existing durable lifecycle where appropriate |
| Engineering, security, CI, and GitHub intelligence | `src/codemind/eng_intel/`, `security_intel/`, `cicd_intel/`, `github/`, `pr_intel/` | Reuse ownership, dependency, test, commit, architecture, and impact evidence |
| Workbench | `src/codemind/web/index.html`, `app.js`, `styles.css` | Add an Agent Analytics workspace and integration management without removing existing workspaces |

The current README lists routes for source search, symbols, callers, graph traversal, route traces, commit diffs, investigations, file context, Code Owners, security, and CI/CD intelligence. G0 records the exact contracts and distinguishes available behavior from partial or heuristic behavior. Its audit deliverables are an architecture audit, reusable-service inventory, integration-gap analysis, dependency map, route/request/response inventory, UI inventory, schema/migration inventory, test baseline, known limitations, and `docs/NON_REGRESSION_BASELINE.md`.

## 3. Target architecture

```mermaid
flowchart LR
  MCP[MCP clients] --> MCPAdapter[MCP adapter]
  REST[Agent REST clients] --> RESTAdapter[Agent REST adapter]
  MCPAdapter --> Service[Shared Agent Gateway services]
  RESTAdapter --> Service
  Service --> Auth[Credential, scope, and repository authorization]
  Service --> Context[Progressive context planner]
  Context --> Existing[Existing CodeMind retrieval, graph, and investigation services]
  Existing --> Evidence[Commit-pinned evidence and limitations]
  Evidence --> Service
  Service --> Telemetry[Durable usage and benchmark events]
  Telemetry --> UI[Agent Analytics workspace]
  Service --> Audit[Existing audit trail]
```

MCP and REST are adapters over the same application service methods, authorization dependency, result schemas, limits, and telemetry hooks. Do not implement tool behavior separately in each transport. Select the MCP SDK, version, and supported transport configuration in G0 after checking compatibility with the project's Python and deployment constraints.

Suggested additive package boundary:

```text
src/codemind/agent_gateway/
  service.py       # shared use cases over existing CodeMind services
  schemas.py       # gateway request/response envelopes
  auth.py          # API credential parsing and scope checks, integrated with current ACLs
  tools.py         # tool definitions and argument bounds
  context.py       # L1/L2/L3 planning, budget and cache policy
  telemetry.py     # request/tool usage events and estimates
  benchmarks.py    # paired baseline and CodeMind run coordination
  rest.py          # additive REST adapter
  mcp_server.py    # MCP adapter
```

This is a suggested boundary, not a mandate to create empty modules. G0 can adjust filenames to fit the actual app layout while keeping the adapter/service separation.

## 4. Gateway contract and tool registry

G0 records a capability entry for each tool and operation with four independent labels: **fully implemented**, **requires new functionality**, **partial language coverage** (including supported languages), and **uses heuristic relationships**. A capability may carry multiple labels. Each entry names its current service/route, tests, permission check, provenance behavior, and limitations. Listing a tool here is a target, not a claim it is already available to agents.

The gateway response envelope should include, where applicable: request and session IDs; repository identity; resolved commit SHA and index version; result data; evidence records with file path, line range, symbol, and provenance; confidence or relationship class; limitations; truncation/budget status; and token-estimation metadata. Preserve uncertainty from the underlying resolver; do not fabricate numeric confidence scores when a service only has a class such as confirmed, heuristic, or unresolved.

All tool inputs need typed validation, bounded traversal, deadlines, and maximum result sizes. Repository authorization must happen before retrieval and before returning evidence. A tool response must state when its evidence is partial or a requested budget prevents complete coverage.

| MCP tool | Candidate existing capability | Work to confirm or add |
|---|---|---|
| `search_codebase` | Repository search and hybrid retrieval | Shared response envelope, filters, budget-aware ranking |
| `get_repository_summary` | X-Ray and engineering overview | Compact L1 summary, clear freshness and coverage labels |
| `get_symbol` | Symbol lookup/detail | Stable gateway identifiers and evidence envelope |
| `get_callers` | Caller endpoint and relationship graph | Bound traversal and expose resolver confidence |
| `get_callees` | Outgoing graph relationships | Confirm coverage and define behavior for unresolved calls |
| `trace_execution` | Route traces and graph traversal | Define supported entry points; distinguish direct and inferred steps |
| `analyze_impact` | Commit diff and PR impact analysis | Normalize request/response; preserve evidence and coverage gaps |
| `find_tests` | Test relationships and CI test recommendations | Confirm per-language coverage and label heuristic matches |
| `get_architecture` | X-Ray and architecture drift analysis | Compact architecture view and source/commit provenance |
| `get_dependencies` | Dependency inventory and security overview | Add bounded detail levels and advisory freshness metadata |
| `get_file_context` | Stored file read and search evidence | Compose relevant snippets and related files under a token budget |
| `investigate_bug` | Bounded AI investigations | Confirm bug intent and provider behavior; retain abstention and citation checks |
| `compare_commits` | Commit diff endpoint | Keep base/head commit identities explicit |
| `get_repository_routes` | Indexed route traces | Return route inventory with handler evidence and language limitations |
| `get_code_ownership` | CODEOWNERS intelligence | Return rule source, matched path, and fallback/unknown state |
| `get_change_history` | GitHub sync and Git history intelligence | Confirm local history availability and bind results to requested refs |

G0 marks each tool as **reusable**, **partial**, **heuristic**, or **new** from observed implementation and tests. Listing a tool here is a target, not a claim it is already available to agents.

## 5. Progressive context engine

The caller can set a maximum context-token budget on each request; enforce a documented server-side cap as well. Return both requested and effective budgets with the response.

Offer three explicit levels over the existing retrieval and evidence services:

- **L1 — Summary:** compact repository and architecture orientation.
- **L2 — Investigation context:** relevant symbol definitions, relationships, execution paths, and tests.
- **L3 — Source context:** full source for selected files plus directly relevant related files.

The context planner ranks existing evidence, removes duplicate spans, estimates token use, and returns the strongest evidence that fits the requested budget. It may compress explanatory text, but must retain exact citations and must not silently drop critical evidence. If the budget blocks full coverage, return a coverage warning and identify omitted result counts or categories.

Cache keys must include tenant/permission context, repository, commit/index version, query and context level, and any retrieval configuration that changes results. Commit changes invalidate commit-specific entries; permission changes must prevent stale cache results from crossing access boundaries. Begin with the smallest cache implementation that meets measured needs; justify new infrastructure before adding it.

## 6. Credentials, authorization, and request limits

Use the current authenticated user and repository permission checks as the authorization source. Add scoped API credentials that resolve to a principal and are restricted to explicit repository access. Store only a strong credential hash and a non-secret display prefix; show the raw key once at creation. Support expiry, revocation, rotation, least-privilege scopes, rate/usage limits, and audit events for creation, revocation, and use. Never accept caller identity or permission claims from request JSON.

Apply authorization consistently to MCP, REST, context cache reads, benchmarks, session history, and analytics filters. Define whether API credentials inherit current user permissions or represent a dedicated service principal during G0; either way, enforce the existing repository-level policy. No gateway tool may execute arbitrary shell commands or treat repository text as instructions.

### Tenant, repository, and commit enforcement

Tenant isolation applies to credentials, sessions, request/tool telemetry, benchmarks, cache keys, and analytics queries. Every request must check the authenticated principal's repository permission and authorization to the requested commit before retrieval or evidence return. Background jobs retain a scoped authorization context and recheck access before returning results. MCP arguments receive the same validation and limits as REST arguments.

### Migration, durability, and observability requirements

- Store agent credentials, sessions, request/tool telemetry, and benchmark records in independent tables where practical. Preserve all current tables and rows; use additive migrations and do not drop or rename columns/tables or change field semantics.
- Test migrations against a copy of the existing database, confirm the existing application works against the upgraded copy, preserve indexes and relationships, and document a tested rollback/recovery procedure.
- Use the existing durable job mechanism for long-running benchmarks and other background work. Telemetry and accepted benchmark records must survive restarts. Instrumentation failure must not alter indexing or retrieval correctness.
- Add structured logs and OpenTelemetry spans/metrics for gateway authorization, tool calls, context planning, provider usage, and benchmarks. Redact secrets and do not log raw source/prompts by default.
- Document every new REST endpoint and MCP tool. Justify every new dependency; preserve existing Compose workflows, configuration options, and defaults.

## 7. Telemetry and savings evidence

Telemetry must survive restarts and remain independent of the indexing/retrieval lifecycle: instrumentation failures must not corrupt ingestion or alter retrieval correctness. Attribute requests using the authenticated principal, not caller-supplied identity.

Record one durable request event and bounded tool-call events with: agent ID, session ID, repository ID, commit SHA, tool, request duration, returned context bytes/size, evidence count, unique files referenced, estimated tokens delivered, provider-reported token counts when available, cache hit/miss, optional model ID, and optional benchmark run ID. Avoid storing full prompts or source excerpts by default. Reuse the audit trail for security-relevant actions and keep detailed usage facts in independent additive telemetry tables.

Every metric needs a type and provenance:

- **Measured:** directly observed from a request or provider usage report.
- **Estimated:** calculated from bytes/text and a named tokenizer or documented estimator; store estimator/version.
- **Benchmark:** produced by a paired, versioned experiment against a defined dataset and commit.

Do not count the same delivered tokens more than once. Keep delivered context tokens distinct from model input/output tokens and from provider billing usage. Store pricing assumptions with version/date and label estimated cost avoided as an estimate. Track query cost, indexing/embedding costs, and net benefit independently so savings does not ignore the cost to build and maintain indexes.

Use these definitions consistently in events, benchmark reports, and dashboard labels:

- `token_savings = baseline_input_tokens - codemind_input_tokens`
- `savings_percentage = token_savings / baseline_input_tokens * 100` when the baseline is positive; otherwise mark it not applicable.
- `context_compression_ratio = uncompressed_context_tokens / delivered_context_tokens` when the delivered count is positive. Label estimates and the counting method.
- `net_economic_savings = estimated_api_cost_avoided - indexing_cost - embedding_cost - query_cost` for a stated time window and pricing version.

Also report retrieval and end-to-end latency, tool-call count, files or exploration steps avoided (with a defined baseline measure), cache hit rate, citation accuracy, answer correctness, indexing/embedding expenditure, query expenditure, and net economic savings. Keep raw per-request counts so rollups can be recomputed. Never describe a file as “avoided” unless the paired baseline records which files or exploration steps were actually used.

### Paired baseline protocol

For each benchmark case, hold constant the repository snapshot, task, model/provider, system/prompt requirements, and output requirements. Record the conventional exploration procedure and its input tokens/time/tool or file exploration, then run the CodeMind-assisted procedure and record equivalent outcomes. Preserve raw per-case results, configuration versions, model/tokenizer identifiers, and citation/correctness review. Report sample count and uncertainty; do not publish a savings percentage until the baseline and CodeMind measurements are comparable. Benchmark answer correctness and citation accuracy alongside token and latency measures.

## 8. Agent Analytics workspace

Every dashboard value must link to underlying request or benchmark records and identify whether it is measured, estimated, or benchmark-derived. Filter results through tenant and repository permissions; show a no-data/insufficient-sample state instead of fabricated values.

Add a new navigation entry without changing or removing the current seven workspaces. Extend the existing HTML/ES-module/CSS UI conventions. Read real backend data and show an empty/insufficient-data state until events exist; never seed production displays with fabricated examples.

1. **Overview:** measured tokens saved, percentage, estimated cost avoided, requests, delivered context, connected agents, and data-quality/sample indicators.
2. **Agent performance:** usage, token efficiency, latency, cache hit rate, and savings by agent.
3. **Session explorer:** tool calls, queries, returned evidence, token method, commit provenance, and paired baseline where one exists.
4. **Benchmarks:** conventional versus CodeMind tokens, latency, retrieval quality, citation accuracy, answer correctness, dataset/model/config provenance.
5. **Repository economics:** indexing and embedding cost, query cost, estimated API savings, net cost benefit, and per-repository breakdown.
6. **Integration manager:** MCP connection details, credential creation/revocation, agent connections and permissions, SDK links, and setup instructions.

UI queries must honor the same tenant and repository access checks as the underlying records. Provide filters and drill-through links to sessions and evidence; do not expose secrets or raw prompts in analytics.

## 9. Phased delivery plan

The G0 audit must produce the architecture audit, reusable-service inventory, integration-gap analysis, dependency map, baseline inventories, test/lint/startup observations, and preservation checklist before implementation files change. Capture representative API schema and UI behavior so later phases can detect contract or interaction regressions.

Gateway workstream identifiers (`G0`–`G9`) are separate from the existing CodeMind implementation phases in the README.

| Phase | Scope | Exit gate |
|---|---|---|
| **G0 — Audit and preservation baseline** | Inventory current features, every route and contract, UI workspaces, schema/migrations, integrations, tests, deployment and known limitations. Map the 16 target tools using Section 4 capability labels. Produce audit deliverables and `docs/NON_REGRESSION_BASELINE.md`; run the existing suite, lint/format checks, and startup/readiness check; capture current results and representative API/UI behavior. | Reviewed baseline and dependency map exist before implementation files change; failures and limitations are recorded, not hidden. |
| **G1 — Shared gateway services** | Add gateway contracts, service facade, authorization hooks, structured result/evidence envelope, bounded execution, timeouts and limits. Wrap existing services without changing their public interfaces. | A small set of use cases works through the shared service and returns commit-pinned evidence; existing endpoints/contracts remain intact. |
| **G2 — MCP server and tools** | Add MCP discovery and the 16 tools over G1. Implement schemas, repository checks, deadlines, output limits, provenance, and capability/coverage reporting. | A compatible client can discover and call supported tools; negative authorization and bounded traversal behavior is demonstrated. |
| **G3 — Agent REST and OpenAPI** | Add versioned additive agent routes, credential lifecycle, scopes, usage limits, auditing, and OpenAPI examples. Reuse G1 service functions and current auth policy. | REST and MCP return equivalent results for shared operations; existing OpenAPI paths and contracts remain unchanged. |
| **G4 — Progressive context** | Implement L1/L2/L3 planning, token budget, deduplication, safe compression, coverage warnings, context packs, session-aware requests, and commit/permission-aware caching. | Same evidence IDs and citations survive context formatting; budget exhaustion is explicit and cache isolation is verified. |
| **G5 — Durable token telemetry** | Add independent additive models/migrations and request/tool instrumentation. Capture measured versus estimated values, cache, latency, provider usage when supplied, and safe attribution. | Events survive restarts, reconcile to request/tool counts, contain no secrets/raw source by default, and never double-count usage. |
| **G6 — Savings benchmarks** | Add frozen benchmark datasets/cases, paired conventional-versus-CodeMind runner, raw metrics, reproducibility metadata, correctness/citation scoring, cost assumptions, and report generation. | A report can be reproduced for an exact commit and clearly separates measured, estimated, and benchmark data. |
| **G7 — Agent Analytics UI** | Add the new workspace and its six sections with authorization-filtered live data, empty states, filters, session/evidence drill-through, and integration manager. | Existing workspaces still operate; all analytics shown can be traced to persisted events or benchmark records. |
| **G8 — Python and TypeScript SDKs** | Provide typed clients, auth configuration, timeouts, retries only for safe/idempotent calls, pagination, errors, and examples. Keep SDK packaging/build tooling isolated from the current Python app and browser UI. | SDK examples run against the documented API and surface commit/citation/limitation fields without discarding them. |
| **G9 — Integrations and release documentation** | Document setup for OpenCode, Claude Code, Cursor, MCP-compatible clients, and custom agents. Publish copyable configs, security guidance, API/MCP references, versioning and support matrix. | Fresh setup is reproducible from README/docs, and every integration example uses the same gateway auth and services. |

### Phase sequencing

G0 is a hard gate. G1 enables both transport adapters; G2 and G3 can proceed independently once its contracts stabilize. G4 builds on G1 retrieval wrappers. G5 instruments the shared request path and should land before credible usage analytics. G6 depends on stable telemetry and explicit baseline procedures. G7 depends on persisted telemetry and benchmark schemas. G8 depends on the REST contract; G9 depends on stable MCP/REST configuration. Release only phases whose regression gates pass.

Keep unfinished phases behind feature flags and preserve existing configuration defaults. Justify all new dependencies. Structured logging, OpenTelemetry spans/metrics, OpenAPI/MCP documentation, and durable background work are part of the relevant phase gates; do not defer them as undocumented follow-up work.

## 10. Per-phase regression gate

At the end of each implementation phase, run the baseline suite and the new phase checks; verify API contract compatibility, current workspaces, database migration against a copy, authorization boundaries, and deployment startup; run lint/format checks; and update docs with shipped functionality and remaining limitations. Do not weaken or delete an existing test to make a phase pass. Stop the next phase while a regression remains unresolved.

Each gate report must list implemented functionality, checks performed and results, compatibility evidence, and remaining limitations. Migration checks must confirm existing records, indexes, relationships, and field semantics are preserved; include a tested rollback/recovery procedure. Preserve Compose workflows and configuration defaults, and keep telemetry durable across application restarts.

## 11. Release acceptance checklist

- Existing CodeMind features, endpoints, database records, UI workspaces, integrations, and Compose workflows remain usable.
- MCP and REST call the same internal application services and enforce the same repository authorization.
- Every target tool advertises its actual capability and limitation; returned evidence identifies repository, commit, path, line, provenance, and confidence class where available.
- Inputs, graph traversals, response size, time, rate, and token budget are bounded; budget-related omissions are explicit.
- API credentials are scoped, hashed, revocable, attributable, and checked against repository permissions.
- Telemetry is durable, permission-filtered, privacy-conscious, and clearly distinguishes provider-measured tokens from estimates.
- Savings claims are backed by paired, reproducible runs; indexing/embedding cost and uncertainty are included.
- Analytics show real persisted values or an honest no-data state.
- SDK and integration instructions are tested against versioned contracts and do not discard provenance.

## 12. Decisions to settle during G0

1. MCP SDK and supported transport modes, based on the target clients and deployment model.
2. Whether API keys represent a user-bound credential or a dedicated service principal, and how they intersect with existing OIDC/local development modes.
3. Token estimator/tokenizer policy for models whose provider does not return usage.
4. Telemetry retention, export/deletion policy, and whether raw query text is stored (recommended default: no).
5. Initial benchmark dataset, conventional exploration protocol, correctness review, and pricing source/version.
6. Cache backend and invalidation events; add Redis or other infrastructure only if the existing stack and measurement justify it.
7. SDK distribution/versioning and where to place Python and TypeScript packages without converting the frontend build system.

## 13. Starting point for the implementation session

Before each phase, inspect the branch and working tree. Never overwrite user changes, reset or clean the tree, rewrite Git history, or force-push. Use a dedicated feature branch when appropriate, make small reviewable changes, and do not commit or push automatically.

Begin with G0 only. Inspect the committed tree and current branch; preserve user changes; enumerate route methods, request/response models, auth dependencies, database models/migrations, UI navigation, adapters, test coverage, and documented deployment options. Run the stated baseline checks and create `docs/NON_REGRESSION_BASELINE.md`. Review that inventory with the owner before selecting exact module boundaries and transport/dependency choices. Do not implement G1 until this audit is complete.

## 14. Requirement coverage matrix

| Supplied brief area | Coverage in this plan |
|---|---|
| Non-destructive development and baseline | Sections 1, 2, 9, 10, 13 |
| Architecture audit, reusable services, gaps, dependencies | Sections 2, 9 (G0), 13 |
| Shared gateway, MCP, REST, OpenAPI, Python/TypeScript SDKs | Sections 3, 4, 9 (G1–G3, G8) |
| Sixteen discoverable tools and capability disclosure | Sections 4, 9 (G0, G2) |
| Progressive L1/L2/L3 context, budgets, cache, packs | Sections 5, 9 (G4) |
| Telemetry, savings formulas, cost, evaluation | Section 7, Section 9 (G5–G6) |
| Agent Analytics and real-data requirement | Section 8, Section 9 (G7) |
| OpenCode, Claude Code, Cursor, custom agents | Section 9 (G8–G9) |
| Credentials, tenant/repository/commit authorization, prompt safety | Sections 3, 4, 6, 8 |
| Additive migrations, durability, logging, OpenTelemetry, dependencies | Sections 1, 6, 9, 10 |
| Per-phase regression, Git and change management | Sections 1, 10, 13 |
| Acceptance criteria present in supplied brief | Section 11 |
