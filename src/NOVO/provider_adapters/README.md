# NOVO provider adapters

These adapters preserve exact model IDs and have lazy SDK imports. No account access or live compatibility is established by mock tests. Before live pilot, install and pin compatible current `openai`, `anthropic`, and `google-genai` SDKs, validate timeout/retry controls and token accounting, and freeze provider-specific settings. Generic temperature/top-p knobs are rejected instead of silently ignored. The runtime owns retries; adapters issue one request.

Official documentation inspected November 19, 2026:

- OpenAI Responses: https://developers.openai.com/api/reference/python/resources/responses/methods/create
- OpenAI reasoning: https://developers.openai.com/api/docs/guides/reasoning
- Anthropic Messages: https://platform.claude.com/docs/en/api/messages
- Anthropic effort: https://platform.claude.com/docs/en/build-with-claude/effort
- Gemini text generation/Interactions: https://aistudio.google.com/docs/text-generation
- Gemini Carbon: https://aistudio.google.com/docs/models/gemini-4-carbon

OpenAI uses Responses with `max_output_tokens` and optional `reasoning.effort`; Anthropic uses Messages with `max_tokens` and optional `output_config.effort`; Google uses Interactions with `generation_config`. No retrieval tools, prior server conversation IDs, aliases, or content fallback are enabled. Provider usage and returned identity can be absent; never manufacture them. Secrets are read by SDK environment conventions only at explicit dispatch. Request/response persistence and cost reconciliation belong to the runtime.

Planner input contracts
-----------------------
`proposal_generation.planning_report(config, manifests)` and the corresponding
review function return `jobs` and explicit `blocked` records. `plan_jobs` returns
only runnable cells. Pass an ingest report (`records`) or its records mapping.
Each eligible call needs a checked `call_packet` and positive `N_c`; each review
target needs its complete admissible scientific dossier and positive `R_ci`.
Unresolved eligibility is never inferred from nonblank source text.

Additional frozen configuration inputs (JSON objects or JSON-file paths):
- `persona_profiles`: mapping of persona IDs to checked, dated scientific evidence.
- `persona_assignments`: list of `call_id`, `task` (`proposal`/`review`),
  `slot_id` (1-based), `persona_id`, and `proposal_uid` for reviews. Complete
  distinct assignments are required within each native-size panel; these same
  assignments are reused across models and replicates.
- `review_focus_assignments`: list of `call_id`, `proposal_uid`, `slot_id`,
  `focus_id`; `review_focus_catalog`: call-ID mapping to `checked: true`,
  `focuses` (focus-ID/operational-definition mapping), and explicit
  `allow_repeats` if the native panel exceeds the applicable catalog.
- `review_format_policy`: frozen common review length/format guidance.
- `permitted_background`: call-ID mapping of approved background packets.

The dispatcher must call `build_request(job, selected_outputs)` before submitting
sequential slots. It includes every preceding selected full scientific proposal
in order, records their hashes, and never trims context. Byte counts are
conservative request budget bounds, not verified provider tokenizer counts.
Live preflight must confirm each full input plus output reservation fits the
actual account/model context and output limits. Offline readiness does not prove
API access or pin the provider environment.

Measurement job contracts
--------------------------
`measurement_jobs.planning_report(config, stage, records)` schedules the exact
P05/P07/P10/P12 templates through the same runner and lazy adapters. A stage
needs an explicit `measurement_models[stage]` and supported settings, optionally
from `measurement_provider_settings[model]`. No generation model is silently
selected as the measurement model. These adapters currently support the same
three exact registered provider model IDs; a different measurement model needs
its own checked registry entry and adapter capability validation.

Each record needs stable `record_id` (or proposal/review UID), `call_id`, and:
- `extract-components`: immutable `sections`; optional frozen
  `component_schema` configuration overrides the explicit default schema.
- `audit-components` / P06: retired 2026-11-20. Planning, rendering, request validation and runner dispatch reject it, including old frozen requests.
- `rephrase`: immutable `sections`, a source/schema-valid `component_record`, and `requested_output` (`whole` or component name).
  The source record must have external
  `verification.scientific_validation = "validated"`; a schema-valid LLM
  response alone never grants that status. P06 is not a prerequisite.
- `extract-review-claims`: `review_sections`, `proposal_sections`, and mapped
  `component_record`; quote checks apply separately to reviews and proposals.
- `match-components`: `target` and `candidate`, each containing `sections` and
  `component_record`; config supplies a frozen `matching_schema` with required
  fields. Validator expects `component_judgments` (one per five primary
  components; each has `component`, `judgment`, `reason`, `target_evidence`,
  `candidate_evidence`), `linked_contribution_judgment` (`judgment`, `reason`),
  and the schema's declared fields. Evidence uses immutable section IDs/quotes.

Only source and structural validity are checked automatically. Every accepted
measurement artifact records pending external scientific validation. Neutral
whole-output coverage remains unvalidated until its text and relationships
receive the planned fidelity check. Model-suggested corrections never overwrite
source records automatically. A failed source quote/schema is a bounded
technical retry; a scientific omission finding is retained for adjudication.

`embedding_encoder.PinnedEncoder` is an optional, lazily imported Transformers
bridge using immutable 40-character revisions for both model and tokenizer,
local-cache-only loading by default, explicit special-token removal and no
truncation. It records actual package versions, token coverage, chunks and cache
identity. No model was downloaded or embedding generated during implementation;
selecting/pinning/installing and validating the actual encoder remains a required
setup step. API reference: https://huggingface.co/docs/transformers/model_doc/auto

Embedding artifacts and external validation
-------------------------------------------
`measurement_pipeline.embed_records(records, encoder, cache_root, ...)` accepts
one immutable text/representation/component row per record. Include `record_id`,
`source_sections`, `text`, `component`, `representation`, and `extraction_version`;
retain sample/call/family/model/condition linkage outside the encoder input. The
canonical untouched whole-text representation is `original_scientific` and must
exactly concatenate source sections with two newlines. Its `audited` flag requires
explicit `source_audited: true`. Other present representations require structural
validation and, by default, an imported external scientific validation decision.
A `verified_neutral` whole narrative additionally requires approved coverage.

Absent components use `text: null` with an explicit `component_status`; they never
call the encoder. Output rows implement the panel-analysis contract (`sample_uid`,
`entity_kind`, `family_id`, `presence_status`, `audited`, `vector`, `provenance`).
Unvalidated missingness remains unaudited. Cache identity includes source/text
hashes, model ID, immutable revisions, representation, component, extraction
version, window/overlap, hidden layer, special-token and pooling policy. No raw
full-text global similarity matrix is created.

`export_validation_packets(records, output_dir)` writes blinded scientific
packets and a separate restricted linkage file. `import_validation_decisions`
requires a reviewer, reason, explicit validated/rejected/unresolved decision,
coverage decision and version. Hashes bind decisions to the exact exported
artifact; changing source/science after export invalidates acceptance. Missing
expert decisions remain unresolved. These functions do not manufacture expert
labels or infer approval from LLM audits.

P06 is retired by user decision (2026-11-20); historical prompt bundles and run files are retained, not executable current stages. P05 deterministic source/schema checks remain. P07 is optional and has not run in the 5816366 pilot. A P05-derived scientific abstract is only a proposed alternative; see the analysis plan before changing representation or primary-analysis settings.
