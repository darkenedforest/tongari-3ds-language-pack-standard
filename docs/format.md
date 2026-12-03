# Pack format v0.3

## Pack directory
- `manifest.json` contains `schema: 2` for a new submission, `game: "00040000000B4A00"`, BCP 47-ish `locale` (e.g. `fr`, `pt-BR`), localized `displayName`, `catalogSha256` (exact catalog bytes, lowercase hex), `credits` (nonempty string array), and `rightsNotes` (nonempty scope/provenance statement).
- `strings.tsv` starts with `id<TAB>text`. One physical line per catalog ID, UTF-8 without BOM. Use the two characters backslash+n for an explicit line break and backslash+backslash for a literal backslash. Actual tab/newline characters inside a value are prohibited. Use NFC (normalization form C).
- Optional `art/<id>.png` contains rights-cleared replacement images at catalog sizes. PNG only. Original assets should remain local; the integration team can render overlay instructions separately. The standard does not grant rights in any submitted file.
- Missing required entries are errors. Missing optional entries are intentional fallbacks selected by the master build. Only an explicit allowEmpty catalog field accepts an empty value. Missing glyphs and unreviewed layouts must be reported separately. A pack cannot supply code, raw binaries, archive members, scripts, or addresses.

## Catalog contract
The integration side generates a base/profile-specific JSON catalog. Format: `{ "schema":1, "game":"00040000000B4A00", "profile":"non-empty name", "entries":[...] }`. IDs are ASCII path-independent identifiers, from the engine's logical namespace plus stable record identity; not a line number assigned by a translation tool. Every entry copies source-required controls into `controls` only, not source prose. `text` entries require `id`, `kind:"text"`, `surface`, `required`, `controls` (array such as `["<P>","<X1>","<c4>","</c>"]`) and may supply conservative fixed limits `maxLines` and `maxCodePoints` per target. `image` entries require `id`, `kind:"image"`, `surface`, `required`, `width`, `height`. Examples are synthetic.

Catalog owners retain a separate private map from logical IDs to container/member/record, language-neutral script instructions, format rules, and version-specific executable locations. If the base revision or catalog changes, rebase entries with a reviewed mapping. No silent positional remapping. Ordered control-flow and effect tags should be checked in the actual game compiler against source context; this public checker compares supported control token counts and color-tag nesting. Runtime validation must additionally check glyph advance, wrap, explicit line breaks, variable expansion, alternate branches, format-specific buffer capacities and all rendered layouts. In particular, a rough character count for one dialogue box does not apply to letter screens or menu choices.

## Integration acceptance
1. Resolve a pack against its fingerprinted catalog. Route strings and art by logical ID. Preserve shared gameplay scripts and patch strings via reviewed target-owned adapters. Verify original bytes before each version-specific write.
2. Build a candidate from the same clean, fingerprinted base. Keep profiles for features whose English/Italian behavior differs; never let copy order pick a winner. Detect overlaps at text record, archive member, and executable range/function levels.
3. Smoke-test both sources separately and the merge. Test loading a previous save, locale persistence and fallback, accents and names, translated 2D screens, and Reginald/Reginaldo options in both locales, including back/cancel, travel, toggles and gameplay effects. Inspect before/after for each changed screen.
4. Distribute a reproducible delta only after provenance and regression checks. Keep full ROMs, proprietary base assets and any restricted translation files out of GitHub. Test the actual 3DS separately from emulator checks before claiming hardware support.

## Terminology
Canonical records include item/product names, spell names, NPC names and catchphrases. Set a referring text entry's optional catalog `termIds` array to the canonical text IDs that must appear in that string. The locale may use optional `termForms` in the manifest, mapping canonical IDs to reviewed alternate translations such as inflections and abbreviated menu labels. Explicit hard-coded references in dialogue, menus and script text must be catalogued. The checker tests literal occurrence; dynamic substitutions, artwork, and intentional catchphrase repetition require in-context QA.

## Version 0.2 additions

Text targets may set orderedControls to true to require the same control sequence as the source. A catalog owner may set allowEmpty on a control-free target to permit a deliberate empty translation. Existing v0.1 manifests and catalogs retain their semantics. Regenerate and validate against the new fingerprint when extending a catalog. The producer and the validator must both support the added fields.
The optional reviewTermIds array records candidate canonical references requiring context review. The optional pack/terminology.tsv can record decisions. The workspace starter creates this file. The catalog hash protects the list of assigned decisions. See terminology-qa.md for the decision names and reporting behavior.

For a legacy schema 1 pack, the optional manifest.menuText object supplies localized captions for the language selector. Its fields are language, more, saved and saveError. The title menu measures labels at a fixed lettering scale. Choose a shorter natural caption when text exceeds the native width.

## Schema 2 submissions

New submissions require input.json and six menuText fields: language, more, saved, saveError, reginald and expandedReginald. New glyph masks are declared in input.json and packaged under glyphs/. Existing schema 1 reference packs can still be checked and previously packaged ZIPs received. Use `python author.py upgrade --locale CODE` on an older working pack before creating a new submission. See [native menus and input](menu-and-keyboard.md).

The optional manifest field `clockFormat` selects `12h` or `24h` for the bag clock in this language. See [the engine guide](engine-guide.md#bag-clock).
