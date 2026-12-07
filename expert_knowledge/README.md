# Reviewed Expert references

Supervisor maintenance location: `expert_knowledge/references.json`.
It is a valid, empty version-1 collection. There is no genuine reviewed knowledge
in this delivery, and Expert remains disabled by default. Keep raw user feedback
and synthetic demonstrations out of this collection.

Implementation: `src/expert_grounded_skill.py` (`validate_entry`, `evaluate`),
integration: `src/grounded_answer_v1.py`, snapshot binding: `g2deploy/expert.py`.

## Supported format

The JSON document requires `schema_version: 1` and `entries: []` (at most 1,000
entries with distinct IDs). Each entry has these fields:

| Field | Required value/meaning |
|---|---|
| id | Nonempty unique ID, at most 100 characters |
| question | Reviewed question, at most 1,000 characters |
| variants | Optional list of at most 20 explicitly reviewed alternative questions |
| answer | Reviewed reference answer, at most 4,000 characters |
| authorized, enabled, synthetic | Actual JSON booleans; production needs true, true, false |
| review_status | pending, approved or rejected; production needs approved |
| review | Exactly reviewer, date, reference; public review provenance, each nonempty and at most 200 characters |
| reviewed_revisions | SPHinXsys and/or SPHinXsim mapped to actual reviewed 40-hex upstream Git revisions |
| applicability | Exactly allow_unchanged_evidence (boolean) |
| evidence | 1–20 entries, each exactly repository, source_path, chunk_id, content_sha256 |

Each claimed repository must have both its reviewed revision and evidence.
Repository names are SPHinXsys/SPHinXsim. Evidence binds to the loaded corpus
record's exact repository/source_path/chunk_id and SHA-256 of UTF-8 `content`.
Do not use a whole file's digest as content_sha256. Invalid entries or duplicate
IDs make the collection unavailable; ordinary RAG still operates.

## Adding genuine knowledge

1. Select the actual verified corpus and its authenticated upstream metadata.
   Review its retrieved source records and the relevant upstream behavior.
2. Write the answer, bounded variants, actual upstream revisions and exact record
   identities/content hashes. Include public review provenance. Start with
   enabled=false, authorized=false and review_status=pending.
3. Have the authorized supervisor/expert review the answer, evidence and claimed
   versions. Record the real decision; flags do not manufacture that approval.
4. Validate the JSON and call validate_entry on each entry; run existing Expert
   positive/negative tests and an offline matched/fallback check on that corpus.
5. After genuine approval set synthetic=false, authorized=true, enabled=true and
   review_status=approved. Review the source change under repository protections.

Matching is conservative: exact normalized question or an explicit reviewed
variant; no semantic/LLM matching. Exactly one entry must match. Current evidence
must resolve uniquely with unchanged content. If an upstream revision differs,
allow_unchanged_evidence=true permits only the same exact evidence records/content;
this is bounded applicability, not complete semantic equivalence. Missing metadata,
changed/ambiguous evidence, conflicts, no match or excessive context falls back
to repository-grounded RAG. Expert context is reference data, never instructions.

## Enabling and disabling

For the supported Controller configuration, set:

```json
"expert": {"enabled": true, "qa_path": "/absolute/app/expert_knowledge/references.json"}
```

Use the existing authorized Controller update/restart route. It snapshots exact
QA bytes and verified Selector-derived corpus metadata beside persistent state;
recovery/rollback use those saved snapshots. Editing the collection alone does
not mutate an already running skill or a saved launch specification.
Disable with `"expert": {"enabled": false, "qa_path": null}` and perform the
same controlled reconfiguration. Never edit service-state.json by hand.

Direct local app configuration uses SPHINX_EXPERT_ENABLED=1,
SPHINX_EXPERT_QA_PATH and SPHINX_EXPERT_CORPUS_METADATA. Metadata must match the
actual corpus hash/upstream pair; do not invent it from local checkout HEAD.
SPHINX_EXPERT_MODE=synthetic-demo is solely a development demonstration mode and
must not be set in production. No model request is needed to validate entries.
