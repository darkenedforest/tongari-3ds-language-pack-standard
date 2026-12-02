# Standard qualification gates

The current [reference qualification record](reference-qualification.md) contains measured production results and the remaining release gates.

| Pass | Outcome needed |
|---|---|
| 1. Source and coverage | Fingerprint each base and patch. Inventory every changed archive, member and executable range. Catalog dialogue, one-line messages, events, tables, items, spells, NPC names and catchphrases, layout text, pictures, and hard-coded strings. Record unknown surfaces as unresolved coverage, never omit them silently. |
| 2. Known-language round trips | Import the existing English and Italian pipelines without replacing their terminology with a new translation. Rebuild each independently and diff each output against its corresponding released baseline. For every intentional difference, record the reason, evidence, and an owner. |
| 3. Shared feature integration | Resolve same-target conflicts by record/function, not copy order. Document how English and Italian feature defaults, menu choices and action handlers map to the merged behavior. Qualify new menu persistence, missing-locale behavior, and old saves without changing game state unexpectedly. |
| 4. Contributor pilot | Have an independent pack target a representative slice: NPC dialogue/incidental speech, spell and item terminology, menus, both text stores, a 2D label, and hard-coded text. Include negative fixtures for dropped control tokens, duplicate IDs, stale catalog, wrong dimensions and inconsistent terminology. |
| 5. Runtime regression | Smoke-test both locales on emulator and actual 3DS. Check early scenes, legibility, Reginald and teacher options, toggle effects, travel, cutoffs, line wraps, compressed resources and all known bug reports. Record exact versions and which scenarios were actually exercised. |

The maintainer must publish a catalog version and compatibility policy before calling the spec stable. Changes that alter IDs, meaning, or file shape require a documented migration path and a version bump. Locale selection and gameplay settings are independent: changing language should not change feature defaults or a save's gameplay state.
