# Producing a real target catalog

Export the local canonical catalog only from a pinned Japanese build and a declared runtime profile. Keep its extracted source text and exact game payloads with their owners. Keep the small, generated catalog separate from any source-workspace reference. Do not use a translated file as the definition of target identity.

| Field in the private source map | Purpose |
|---|---|
| target ID and surface | Persistent contributor key and coverage classification |
| game/update hash and locale mode | Prevent applying a mapping to a similarly named but incompatible revision |
| container, member and logical record/page | Separate archive path, subresource and location inside the decoded resource |
| context and branches | Actor, scene, page/item/pane; dialogue and alternate character/gender cases |
| required controls, locations and constraints | Count/order/position policies, glyph set and width policy, fixed buffer, art shape |
| terminology links | Canonical target IDs for literal terms; linked canonical table fields for runtime substitution |
| base/source fingerprint and merge decision | Verify source bytes before insertion, with decisions and tests for conflicting behaviors |

Keep engine addresses and relocations in version-specific private adapters, not public contributor manifests. A change in registry/version must never silently change the meaning of an ID. If a target disappears, retain a migration record and require an explicit rebase.

Legacy Italian `b`, `m` and `i` files may become an import source once the exact upstream commit, source batch fingerprints and unit-ID-to-target map are pinned. One legacy unit may point to several equal Japanese source pages. Override precedence is imported from a reviewed map, not inferred from file order. A legacy import produces a coverage report including unmapped, absent and conflicting targets and cannot pass the full catalog silently.

Public JSON Schemas provide editor assistance; the executable validator additionally checks the exact catalog hash, target uniqueness, cross-references, control token counts, TSV normalization and artwork metadata.
