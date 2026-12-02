# Deliver one independently valid language pack

- Translate one locale at a time. Use the assigned base/profile catalog. Keep every stable target ID exactly as provided; never assign new IDs or edit the catalog to force a pass.
- Follow the source context by scene, speaker, item, or UI pane. Preserve choices, format/control codes, variable placeholders, names, and gameplay branches. Reuse one glossary across dialogue, item tables, menus, and artwork. Flag unclear translations for review instead of guessing.
- Deliver the pack defined in `docs/format.md`. Keep translated hard-coded UI as strings keyed to catalog targets. Keep new features and ARM edits out of a language pack.
- Use local game data as reference only. Never copy base assets, full archives, dumps, original text corpora, executables, save files, or another project's assets into this repository. Verify the right to submit any replacement art, font, or translation. If an art change requires source assets, submit only original additive art or an agreed rights-cleared recipe.
- Run the validator with the exact catalog. Inspect line breaks and all changed 2D art in context; supply a private QA report covering accents, placeholders, alternate player/gender branches, and every changed screen. Do not describe the translation as complete until all required targets pass and gameplay QA is recorded.
