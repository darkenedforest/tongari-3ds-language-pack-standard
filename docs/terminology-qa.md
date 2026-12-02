# Terminology and repeat-dialogue QA

Build the canonical term inventory from actual game records, not from translations guessed from dialogue. Record existing locale names independently so preservation and deliberate harmonization are separate decisions.

- **Items:** primary display name, plural, inventory label, recipe/shop references, and any hard-coded occurrence in dialogue or executable strings.
- **Magic:** canonical spell or incantation, display/menu label, tutorial and quest references; distinguish a spell name from the words a player is supposed to enter.
- **NPCs:** stable NPC ID, display name, title or shortened form, character-specific catchphrase, and dialogue that hard-codes any of them. Record legitimate grammatical forms per locale. Keep names tied to NPC IDs, not similar spellings.
- **Catchphrases:** distinguish an NPC field expanded dynamically from deliberately repeated prose in a particular dialogue page. Check the clean Japanese record, both upstream releases, the screenshot, and a second scene using the same NPC before changing a phrase globally.
- **Artwork:** run the same glossary review on every affected sign, menu image, board or magazine. The text validator cannot read baked-in text. Record the target ID, screen, expected approved phrase, before/after and reviewer disposition.
- **Menus and code:** link literal references to the same terminology ID as dialogue. A shorter pane label needs an explicit approved alternate form plus a layout check. Never attach executable replacements to a translator's pack.

Example: `term.spell.demo` is the source of truth. The message target, tutorial title and fixed UI string can reference the same ID. This checks vocabulary without forcing identical sentence grammar across locales.

The catalog need not list dynamic insertions as fixed literal occurrences: keep their control tokens, test the runtime substitution against the correct term table, and record a case with maximum plausible rendered width. All these checks apply when importing existing languages as well as new packs.
